import os
import sys
import json
import base64
import asyncio
from anthropic import Anthropic
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# Initialize the Anthropic client
# Make sure ANTHROPIC_API_KEY is in the environment
client = Anthropic()

MODEL_NAME = "claude-haiku-4-5-20251001"

def run_triage_agent(ticket_data: dict) -> dict:
    """Uses an LLM to triage the incoming ticket and output JSON matching TriageResult."""
    
    system_prompt = "You are a customer support triage agent. Classify the ticket, determine urgency, assign a priority score (1-100), and provide reasoning. Be strict about the schema."
    
    user_prompt = f"Ticket ID: {ticket_data.get('ticket_id')}\nSubject: {ticket_data.get('subject')}\nDescription: {ticket_data.get('description')}"
    
    triage_schema = {
        "type": "object",
        "properties": {
            "category": {"type": "string", "description": "The category of the issue (e.g., Billing, Technical, Account)"},
            "urgency": {"type": "string", "description": "Urgency level (e.g., Low, Medium, High, Critical)"},
            "priority_score": {"type": "integer", "description": "A score from 1-100 indicating priority"},
            "reasoning": {"type": "string", "description": "Explanation for the classification"}
        },
        "required": ["category", "urgency", "priority_score", "reasoning"]
    }
    
    # Define the tool using the hardcoded schema
    triage_tool = {
        "name": "output_triage_result",
        "description": "Output the final triage classification.",
        "input_schema": triage_schema
    }
    
    response = client.messages.create(
        model=MODEL_NAME,
        max_tokens=1024,
        timeout=60.0,
        system=system_prompt,
        tools=[triage_tool],
        tool_choice={"type": "tool", "name": "output_triage_result"},
        messages=[
            {"role": "user", "content": user_prompt}
        ]
    )
    
    # Extract the tool use arguments
    for block in response.content:
        if block.type == 'tool_use' and block.name == 'output_triage_result':
            return block.input
            
    return {}

def run_extraction_agent(ticket_data: dict) -> dict:
    """Uses an LLM to extract relevant text and entities from the ticket attachments."""
    
    system_prompt = "You are a data extraction agent. Review the provided attachments (text logs or images) and extract the key information and entities."
    
    content_blocks = [
        {"type": "text", "text": f"Please extract data from these attachments for Ticket: {ticket_data.get('subject')}\n"}
    ]
    
    attachments = ticket_data.get('attachments', [])
    if not attachments:
        content_blocks.append({"type": "text", "text": "No attachments provided."})
    else:
        for filename in attachments:
            filepath = os.path.join('data', 'attachments', filename)
            if not os.path.exists(filepath):
                continue
                
            if filename.endswith(('.png', '.jpg', '.jpeg')):
                with open(filepath, "rb") as image_file:
                    header = image_file.read(4)
                    image_file.seek(0)
                    image_data = base64.b64encode(image_file.read()).decode('utf-8')
                    if header.startswith(b'\xff\xd8'):
                        media_type = 'image/jpeg'
                    elif header.startswith(b'\x89PNG'):
                        media_type = 'image/png'
                    else:
                        media_type = f"image/{filename.split('.')[-1].replace('jpg', 'jpeg')}"
                        
                    content_blocks.append({
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": media_type,
                            "data": image_data
                        }
                    })
            else:
                with open(filepath, "r", encoding="utf-8") as f:
                    file_text = f.read()
                    content_blocks.append({"type": "text", "text": f"--- Attachment: {filename} ---\n{file_text}\n"})
    
    extraction_schema = {
        "type": "object",
        "properties": {
            "extracted_text": {"type": "string", "description": "Text extracted from attachments"},
            "key_entities": {"type": "array", "items": {"type": "string"}, "description": "Key entities like error codes, dates, etc."}
        },
        "required": ["extracted_text", "key_entities"]
    }

    extraction_tool = {
        "name": "output_extraction_result",
        "description": "Output the extracted text and entities.",
        "input_schema": extraction_schema
    }
    
    response = client.messages.create(
        model=MODEL_NAME,
        max_tokens=1024,
        timeout=60.0,
        system=system_prompt,
        tools=[extraction_tool],
        tool_choice={"type": "tool", "name": "output_extraction_result"},
        messages=[
            {"role": "user", "content": content_blocks}
        ]
    )
    
    for block in response.content:
        if block.type == 'tool_use' and block.name == 'output_extraction_result':
            return block.input
            
    return {}

async def _run_retrieval_agent_async(ticket_data: dict, extraction_result: dict) -> dict:
    server_params = StdioServerParameters(
        command=sys.executable,
        args=["mcp_server.py"]
    )
    
    retrieval_schema = {
        "type": "object",
        "properties": {
            "relevant_articles": {"type": "array", "items": {"type": "string"}},
            "similar_tickets": {"type": "array", "items": {"type": "string"}},
            "ticket_history": {"type": "string"}
        },
        "required": ["relevant_articles", "similar_tickets", "ticket_history"]
    }
    
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            mcp_tools = await session.list_tools()
            
            anthropic_tools = []
            for tool in mcp_tools.tools:
                anthropic_tools.append({
                    "name": tool.name,
                    "description": tool.description,
                    "input_schema": tool.inputSchema
                })
                
            output_tool = {
                "name": "output_retrieval_result",
                "description": "Output the final retrieved context.",
                "input_schema": retrieval_schema
            }
            anthropic_tools.append(output_tool)
            
            user_prompt = f"Ticket Subject: {ticket_data.get('subject')}\nTicket Description: {ticket_data.get('description')}\nExtracted Data: {json.dumps(extraction_result)}\nPlease search the KB, find similar tickets, and get ticket history for customer {ticket_data.get('customer_id')}. Finally, call output_retrieval_result."
            
            messages = [{"role": "user", "content": user_prompt}]
            
            # Loop for tool calling (ReAct loop)
            for _ in range(5):
                response = client.messages.create(
                    model=MODEL_NAME,
                    max_tokens=1024,
                    timeout=60.0,
                    system="You are a retrieval agent. Use tools to gather context, then output the final result.",
                    tools=anthropic_tools,
                    messages=messages
                )
                
                messages.append({"role": "assistant", "content": response.content})
                
                tool_results = []
                final_result = None
                
                for block in response.content:
                    if block.type == "tool_use":
                        if block.name == "output_retrieval_result":
                            final_result = block.input
                        else:
                            # Call MCP tool
                            result = await session.call_tool(block.name, arguments=block.input)
                            tool_content = result.content[0].text if result.content else ""
                            tool_results.append({
                                "type": "tool_result",
                                "tool_use_id": block.id,
                                "content": tool_content
                            })
                            
                if final_result:
                    return final_result
                    
                if not tool_results:
                    break
                    
                messages.append({"role": "user", "content": tool_results})
                
    return {}

def run_retrieval_agent(ticket_data: dict, extraction_result: dict) -> dict:
    return asyncio.run(_run_retrieval_agent_async(ticket_data, extraction_result))

def run_drafting_agent(ticket_data: dict, triage_result: dict, retrieval_result: dict) -> dict:
    system_prompt = "You are a customer support drafting agent. Write a response based on the context and triage info."
    
    user_prompt = f"Ticket: {ticket_data}\nTriage: {json.dumps(triage_result)}\nContext: {json.dumps(retrieval_result)}\nDraft the resolution."
    
    draft_schema = {
        "type": "object",
        "properties": {
            "draft_response": {"type": "string"},
            "confidence_score": {"type": "integer"},
            "citations": {"type": "array", "items": {"type": "string"}},
            "needs_human_review": {"type": "boolean"}
        },
        "required": ["draft_response", "confidence_score", "citations", "needs_human_review"]
    }
    
    draft_tool = {
        "name": "output_draft_resolution",
        "description": "Output the final drafted resolution.",
        "input_schema": draft_schema
    }
    
    response = client.messages.create(
        model=MODEL_NAME,
        max_tokens=1024,
        timeout=60.0,
        system=system_prompt,
        tools=[draft_tool],
        tool_choice={"type": "tool", "name": "output_draft_resolution"},
        messages=[{"role": "user", "content": user_prompt}]
    )
    
    for block in response.content:
        if block.type == 'tool_use' and block.name == 'output_draft_resolution':
            return block.input
            
    return {}
