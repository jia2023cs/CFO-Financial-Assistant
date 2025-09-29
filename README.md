# CFO Financial Assistant

A hybrid AI CFO Financial Assistant that combines LLM intelligence with hard-coded financial calculations for accuracy.

## Features

- **Revenue vs Budget Analysis** - Compare actual vs budgeted revenue
- **Gross Margin Trends** - Track gross margin over time
- **Opex Breakdown** - Analyze operating expenses by category
- **Cash Runway** - Calculate remaining runway based on burn rate
- **Interactive Charts** - Visualize financial data with Plotly
- **PDF Export** - Export key financial reports 

## Setup

1. **Install dependencies:**
```bash
pip install -r requirements.txt
```
2. **Set up OpenAI API key:**
Create a `.env` file or set environment variable:
```bash
export OPENAI_API_KEY="your-api-key-here"
```
3. **Run the application:**
```bash
streamlit run app.py
```
## Testing
Run tests with pytest:
```bash
pytest tests/ -v
```

## Project Structure

```
├──README.md              # This file
├── app.py                 # Streamlit web interface
├── requirements.txt       # Python dependencies
├── agent/                 # AI agent code
│  └── agent.py          # Main agent implementation 
├── fixtures/              # Sample data files
│   └── sample_data.xlsx  # Financial data
└── tests/                 # Test 
    └── test_agent.py     # Agent tests
    
