import streamlit as st
from agent.agent import Agent
import plotly.io as pio
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
import io

st.set_page_config(page_title="CFO_Financial_Assistant", layout="centered")
st.title("🤖 CFO_Financial_Assistant")
st.sidebar.markdown("### Example Questions")
st.sidebar.markdown("""
- What was June 2025 revenue vs budget?
- Show gross margin for Q2 2025
- Break down opex for last month
- What's our cash runway?
""")

if "agent" not in st.session_state:
    st.session_state.agent = Agent()
if "history" not in st.session_state:
    st.session_state.history = []

question = st.chat_input("Ask any financial question...")

if question:
    with st.spinner("🧠 AI is analyzing..."):
        response = st.session_state.agent.ask(question)
    st.session_state.history.append(response)

for chat in st.session_state.history:
    messages = chat["messages"]

    with st.chat_message("user"):
        st.write(messages[0][1])

    with st.chat_message("assistant"):
        for role, content in messages:
            if role == "assistant":
                st.write(content)
            elif role == "figure_json":
                try:
                    st.plotly_chart(pio.from_json(content), use_container_width=True)
                except:
                    pass

if st.session_state.history:
    st.sidebar.markdown("### Actions")
    if st.sidebar.button("Clear History"):
        st.session_state.history = []
        st.rerun()

    if st.sidebar.button("Export PDF"):
        buffer = io.BytesIO()
        pdf = canvas.Canvas(buffer, pagesize=letter)
        width, height = letter

        pdf.setFont("Helvetica-Bold", 16)
        pdf.drawString(50, height - 50, "CFO Financial Summary")

        y = height - 100
        pdf.setFont("Helvetica", 10)

        for chat in st.session_state.history[-2:]:
            messages = chat["messages"]

            for role, content in messages:
                if role == "assistant":
                    lines = content.split('\n')

                    pdf.setFont("Helvetica-Bold", 12)
                    pdf.drawString(50, y, lines[0])
                    y -= 25

                    pdf.setFont("Helvetica", 9)
                    for line in lines[1:]:  
                        if line.strip():
                            pdf.drawString(50, y, line.strip())
                            y -= 15
                            if y < 100: 
                                break

                    y -= 20
                    break

        pdf.save()
        buffer.seek(0)

        st.sidebar.download_button(
            label="Download PDF Report",
            data=buffer.getvalue(),
            file_name="financial_summary.pdf",
            mime="application/pdf")

