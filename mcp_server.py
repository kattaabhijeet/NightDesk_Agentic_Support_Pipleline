from mcp.server.fastmcp import FastMCP
import json

# Initialize FastMCP server
mcp = FastMCP("NightDesk_KB_Server")

# Load sample data
with open('data/sample_kb.json', 'r') as f:
    knowledge_base = json.load(f)
    
with open('data/sample_tickets.json', 'r') as f:
    tickets = json.load(f)

@mcp.tool()
def search_knowledge_base(query: str) -> str:
    """Search the knowledge base for articles related to the query."""
    # Simple mock search
    results = [kb for kb in knowledge_base if query.lower() in kb['title'].lower() or query.lower() in kb['content'].lower()]
    return json.dumps(results) if results else "No relevant articles found."

@mcp.tool()
def get_similar_resolved_tickets(ticket_text: str) -> str:
    """Find past resolved tickets similar to the incoming ticket by keyword matching."""
    keywords = [w.lower() for w in ticket_text.split() if len(w) > 3]
    resolved = [t for t in tickets if t.get('status') == 'resolved']
    results = []
    for t in resolved:
        haystack = (t.get('subject', '') + ' ' + t.get('description', '')).lower()
        if any(kw in haystack for kw in keywords):
            results.append({
                "id": t['ticket_id'],
                "subject": t['subject'],
                "resolution": t.get('resolution', 'See ticket for details.')
            })
    if not results:
        return "No similar resolved tickets found."
    return json.dumps(results)

@mcp.tool()
def get_ticket_history(customer_id: str) -> str:
    """Retrieve past ticket history for a specific customer."""
    history = [t for t in tickets if t['customer_id'] == customer_id]
    return json.dumps(history) if history else "No previous tickets found for this customer."

if __name__ == "__main__":
    # Start the MCP server using stdio transport
    mcp.run(transport='stdio')
