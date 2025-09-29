import pytest
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent.agent import Agent
import pandas as pd

def test_agent_creation():
    """Test that Agent can be created successfully"""
    agent = Agent()
    assert agent.ds is not None
    assert hasattr(agent.ds, 'actuals')
    assert hasattr(agent.ds, 'budget')

def test_agent_revenue_query():
    """Test agent can answer revenue questions"""
    agent = Agent()
    result = agent.ask('June 2025 revenue vs budget')

    assert 'messages' in result
    messages = result['messages']
    assert len(messages) >= 2
    assert messages[0][0] == 'user'
    assert messages[1][0] == 'assistant'

    chart_found = any(msg[0] == 'figure_json' for msg in messages)
    assert chart_found, "Chart should be included in revenue query"
