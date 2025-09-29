import os, re, json
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from pydantic import BaseModel
from langgraph.graph import StateGraph, END
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.output_parsers import StrOutputParser
from functools import partial

DATA_PATH = "/Users/jiajing/Desktop/cs/CFO_Financial_Assistant/fixtures/sample_data.xlsx"
load_dotenv(dotenv_path="/Users/jiajing/Desktop/cs/LLMS/key.env")

llm = ChatOpenAI(model="gpt-4o", temperature=0.1)
json_parser = JsonOutputParser()

class DataStore:
    def __init__(self, path=None):
        path = path or DATA_PATH
        xls =pd.ExcelFile(path)
        self.actuals = pd.read_excel(xls, "actuals")
        self.budget = pd.read_excel(xls, "budget")
        self.cash = pd.read_excel(xls, "cash")
        self.fx = pd.read_excel(xls, "fx")
        for df in [self.actuals, self.budget, self.cash, self.fx]:
            df["month"]= pd.to_datetime(df["month"])

        self.fx_map = self.fx.set_index(["month","currency"])["rate_to_usd"].to_dict()
        self.actuals=self._to_usd(self.actuals)
        self.budget=self._to_usd(self.budget)

    def _to_usd(self, df: pd.DataFrame):
        rate = [self.fx_map.get((m, c), 1.0) for m, c in zip(df["month"], df["currency"])]
        out=df.copy()
        out["amount_usd"] = out["amount"] * np.array(rate)
        return out 
    
    def last_month(self):
        return max(self.actuals["month"].max(), self.budget["month"].max())
    
    def _sum(self, df, month, account):
        q = df[df["month"].eq(month)]
        if account:
            q = q[q["account_category"].astype(str).str.contains(account, regex=False)]
        return float(q["amount_usd"].sum())
    
#-------metrics-------
    def revenue_vs_budget(self, month):
        actual = self._sum(self.actuals, month, "Revenue")
        budget = self._sum(self.budget, month, "Revenue")
        fig = go.Figure(data=[
            go.Bar(name="Actual", x=["Revenue"], y=[actual]),
            go.Bar(name="Budget", x=["Revenue"], y=[budget]),]).update_layout(barmode="group", title=f"Revenue vs Budget — {month.strftime('%Y-%m')}")
        return {"actual":actual, "budget":budget, "variance":actual-budget, "chart":fig.to_json()}
    
    def gross_margin_trend(self, months):
        data = []
        for m in months:
            rev = self._sum(self.actuals, m, "Revenue")
            cogs = self._sum(self.actuals, m, "COGS")
            gm = (rev-cogs)/rev*100 
            data.append({"month":m, "gm_pct":gm})

        df = pd.DataFrame(data)
        fig = go.Figure(go.Scatter(x=df["month"], y=df["gm_pct"], mode="lines+markers")).update_layout(title="Gross Margin Trend")
        return {"data":data, "chart":fig.to_json()}

    def opex_breakdown(self, month):
        q = self.actuals[(self.actuals["month"].eq(month)) & (self.actuals["account_category"].str.startswith("Opex:"))]
        breakdown = q.groupby("account_category")["amount_usd"].sum().to_dict()
        fig = go.Figure(go.Pie(labels=list(breakdown.keys()), values=list(breakdown.values())))\
               .update_layout(title=f"Opex Breakdown — {month.strftime('%Y-%m')}")
        return {"breakdown":breakdown, "chart":fig.to_json()}

    def cash_runway(self):
        latest_cash = self.cash.sort_values("month").iloc[-1]["cash_usd"]
        recent_months = self.actuals["month"].sort_values().tail(3).unique()
        burns = []
        for m in recent_months:
            rev = self._sum(self.actuals, m, "Revenue")
            cogs = self._sum(self.actuals, m, "COGS")
            opex = self.actuals[(self.actuals["month"]==m) & (self.actuals["account_category"].str.startswith("Opex:"))]["amount_usd"].sum()
            burns.append(cogs + opex - rev)
        avg_burn = np.mean(burns)
        runway = abs(latest_cash / avg_burn) if avg_burn != 0 else 999
        return {"cash":latest_cash, "burn":avg_burn, "runway":runway}

#----state---
class AgentState(BaseModel):
    question:str
    intent:str=""
    params:dict={}
    result:dict={}
    messages:list=[]

#------agent--------
def llm_analyze_question(state, ds):
    prompt = ChatPromptTemplate.from_template("""
    Analyze this financial question and extract two elements:
    1. Intent (one of revenue_vs_budget, gross_margin_trend, opex_breakdown, cash_runway, unknown)
    2. Months mentioned (return as list of YYYY-MM strings, or ["default"] if none specified)

    Question: "{question}"

    {format_instructions}

    Examples:
    "May 2022 revenue vs budget" → {{"intent": "revenue_vs_budget", "months": ["2025-06"]}}
    "Q1 gross margin" → {{"intent": "gross_margin_trend", "months": ["2024-01", "2024-02", "2024-03"]}}
    "opex last month" → {{"intent": "opex_breakdown", "months": ["default"]}}
    "cash runway" → {{"intent": "cash_runway", "months": []}}""")

    chain = prompt | llm | json_parser

    analysis = chain.invoke({
        "question": state.question,
        "format_instructions": json_parser.get_format_instructions()
    })

    state.intent = analysis.get("intent", "unknown")
    months_list = analysis.get("months", ["default"])

    if months_list == ["default"]:
        state.params = {"months": [ds.last_month()]}
    else:
        months = [pd.Timestamp(m + "-01") for m in months_list]
        state.params = {"months": months}
    return state
    
def run_tools(state, ds):
    months = state.params["months"] 
    if state.intent == "revenue_vs_budget":
        
        state.result = ds.revenue_vs_budget(months[0])
    elif state.intent == "gross_margin_trend":
        state.result = ds.gross_margin_trend(months)
    elif state.intent == "opex_breakdown":
        state.result = ds.opex_breakdown(months[0])
    elif state.intent== "cash_runway":
        state.result = ds.cash_runway()
    else:
        state.result = {"error": "Unknown intent"}
    return state
    
        

def llm_respond(state, ds):
    prompt = ChatPromptTemplate.from_template("""
    You are a CFO assistant. Present the financial data with a clear title.

    Question: {question}
    Intent: {intent}
    Results: {result}

    YOU MUST FOLLOW THIS EXACT FORMAT - NO EXCEPTIONS:

    Line 1: [TITLE]
    Line 2: Empty line
    Line 3: • First data point
    Line 4: • Second data point
    Line 5: • Third data point

    EXAMPLE (copy this format exactly):
    Revenue vs Budget - June 2025

    • Actual Revenue: $1,014,896.00
    • Budgeted Revenue: $1,072,687.68
    • Variance: -$57,791.68

    RULES:
    - Each bullet point on separate line
    - Never combine data on same line
    - Use newline after each bullet point
    - Format: "• Description: Value"

    FAILURE TO FOLLOW = ERROR

    """)
    chain = prompt | llm | StrOutputParser()
    response_text = chain.invoke({
        "question": state.question,
        "intent": state.intent,
        "result": state.result
    })
    state.messages = [("user", state.question), ("assistant", response_text)]

    if "chart" in state.result:
        state.messages.append(("figure_json", state.result["chart"]))
    return state

class Agent:
    def __init__(self, data_path=None):
        self.ds = DataStore(data_path)

        sg = StateGraph(AgentState)
        sg.add_node("analyze", partial(llm_analyze_question, ds=self.ds))
        sg.add_node("tools",partial(run_tools, ds=self.ds))
        sg.add_node("respond", partial(llm_respond, ds=self.ds))
        sg.set_entry_point("analyze")
        sg.add_edge("analyze", "tools")
        sg.add_edge("tools", "respond")
        sg.add_edge("respond", END)
        self.graph = sg.compile()

    def ask(self, question):
        init = AgentState(question=question)
        result = self.graph.invoke(init)
        return {"messages": result.messages if hasattr(result, 'messages') else result.get('messages', [])}




