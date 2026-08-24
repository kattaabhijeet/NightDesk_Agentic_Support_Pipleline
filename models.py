from pydantic import BaseModel, Field

class IncomingTicket(BaseModel):
    ticket_id: str
    customer_id: str
    subject: str
    description: str
    attachments: list[str] = Field(default_factory=list, description="List of attachment filenames/paths")

class TriageResult(BaseModel):
    category: str = Field(description="The category of the issue (e.g., Billing, Technical, Account)")
    urgency: str = Field(description="Urgency level (e.g., Low, Medium, High, Critical)")
    priority_score: int = Field(description="A score from 1-100 indicating priority")
    reasoning: str = Field(description="Explanation for the classification")

class ExtractionResult(BaseModel):
    extracted_text: str = Field(description="Text extracted from attachments")
    key_entities: list[str] = Field(description="Key entities like error codes, dates, etc.", default_factory=list)

class RetrievalResult(BaseModel):
    relevant_articles: list[str] = Field(description="Snippets or links to relevant knowledge base articles", default_factory=list)
    similar_tickets: list[str] = Field(description="Summaries of similar past resolved tickets", default_factory=list)
    ticket_history: str = Field(description="Past interactions with the customer")

class DraftResolution(BaseModel):
    draft_response: str = Field(description="The proposed response to the customer")
    confidence_score: int = Field(description="A score from 1-100 indicating confidence in the resolution")
    citations: list[str] = Field(description="Sources used to draft the resolution", default_factory=list)
    needs_human_review: bool = Field(description="Whether a human should review before sending")
