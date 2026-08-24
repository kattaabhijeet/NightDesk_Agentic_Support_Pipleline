from flask import Flask, render_template, request, jsonify
import json
import os
from dotenv import load_dotenv

load_dotenv()

from agents import run_triage_agent, run_extraction_agent, run_retrieval_agent, run_drafting_agent

app = Flask(__name__)

# Load sample data
with open('data/sample_tickets.json', 'r') as f:
    sample_tickets = json.load(f)

@app.route('/')
def index():
    return render_template('index.html', tickets=sample_tickets)

@app.route('/tickets', methods=['POST'])
def process_ticket():
    data = request.json

    # --- Input Validation ---
    ticket_id = data.get('ticket_id') if data else None
    if not ticket_id:
        return jsonify({"status": "error", "message": "ticket_id is required"}), 400

    ticket = next((t for t in sample_tickets if t['ticket_id'] == ticket_id), None)
    if not ticket:
        return jsonify({"status": "error", "message": f"Ticket '{ticket_id}' not found"}), 404

    try:
        # Run Triage Agent (Real LLM call)
        print(f"Running Triage Agent for {ticket_id}...")
        triage_result = run_triage_agent(ticket)

        # Run Extraction Agent (Real LLM call)
        print(f"Running Extraction Agent for {ticket_id}...")
        extraction_result = run_extraction_agent(ticket)

        # Run Retrieval Agent (MCP Client + LLM)
        print(f"Running Retrieval Agent for {ticket_id}...")
        retrieval_result = run_retrieval_agent(ticket, extraction_result)

        # Run Drafting Agent (LLM)
        print(f"Running Drafting Agent for {ticket_id}...")
        draft_resolution = run_drafting_agent(ticket, triage_result, retrieval_result)

        return jsonify({
            "status": "success",
            "ticket_id": ticket_id,
            "triage": triage_result,
            "extraction": extraction_result,
            "retrieval": retrieval_result,
            "draft": draft_resolution
        })

    except Exception as e:
        print(f"Pipeline error for {ticket_id}: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)
