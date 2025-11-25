import streamlit as st
import requests
import pandas as pd
import plotly.graph_objects as go
import os

# Configuration - Use environment variable for deployed API URL
API_URL = os.getenv("API_URL", "http://localhost:8000")

st.set_page_config(
    page_title="AI Transcript Grading System",
    page_icon="📝",
    layout="wide"
)

st.title("📝 AI-Powered Transcript Grading System")
st.markdown("---")

# Sidebar
with st.sidebar:
    st.header("ℹ️ About")
    st.info(
        "This system uses AI (Sentence Transformers) to evaluate transcripts "
        "based on keyword matching, semantic similarity, and length criteria."
    )


# Main content
col1, col2 = st.columns([1, 1])

with col1:
    st.subheader("Input Transcript")
    transcript = st.text_area(
        "Enter or paste the transcript to be graded:",
        height=300,
        placeholder="Type or paste the presentation transcript here..."
    )
    
    score_button = st.button("Score Transcript", type="primary", use_container_width=True)

with col2:
    st.subheader("Grading Results")
    results_placeholder = st.empty()

# Score transcript
if score_button:
    if not transcript.strip():
        st.error("Please enter a transcript to score.")
    else:
        with st.spinner("Analyzing transcript..."):
            try:
                response = requests.post(
                    f"{API_URL}/score",
                    json={"transcript": transcript},
                    timeout=30
                )
                
                if response.status_code == 200:
                    result = response.json()
                    
                    with results_placeholder.container():
                        # Overall score display
                        score = result['overall_score']
                        max_score = result.get('max_score', 100)
                        percentage = result.get('percentage', 0)
                        
                        col_a, col_b, col_c = st.columns(3)
                        
                        with col_a:
                            st.metric("Score", f"{score:.1f}/{max_score}")
                        with col_b:
                            st.metric("Percentage", f"{percentage:.1f}%")
                        with col_c:
                            st.metric("Word Count", result['total_word_count'])
                        
                        st.markdown("---")
                        
                        # Criterion breakdown
                        st.subheader("Per-Criterion Breakdown")
                        
                        for criterion in result['criteria']:
                            with st.expander(
                                f"**{criterion['criterion_id']}**: {criterion['name']} "
                                f"({criterion['score']:.1f}/{criterion['weight']})",
                                expanded=False
                            ):
                                col_x, col_y = st.columns([2, 1])
                                
                                with col_x:
                                    st.markdown(f"**Score:** {criterion['score']:.2f}/{criterion['weight']} ({criterion['percentage']:.1f}%)")
                                    if criterion.get('keywords_found'):
                                        st.markdown(f"**Keywords Found:** {', '.join(criterion['keywords_found'])}")
                                    st.markdown(f"**Feedback:** {criterion['feedback']}")
                                
                                with col_y:
                                    # Normalize percentage to 0-1 range for progress bar
                                    progress_value = min(criterion['percentage'] / 100, 1.0)
                                    st.progress(progress_value, text=f"{criterion['percentage']:.1f}%")
                        
                        # Visualization
                        st.markdown("---")
                        st.subheader("Score Visualization")
                        
                        df = pd.DataFrame(result['criteria'])
                        
                        fig = go.Figure(data=[
                            go.Bar(
                                x=df['criterion_id'],
                                y=df['score'],
                                text=df['score'].round(1),
                                textposition='outside',
                                marker_color='lightblue'
                            )
                        ])
                        
                        fig.update_layout(
                            title="Score by Criterion",
                            xaxis_title="Criterion",
                            yaxis_title="Score (0-100)",
                            yaxis_range=[0, 110],
                            height=400
                        )
                        
                        st.plotly_chart(fig, use_container_width=True)
                
                else:
                    st.error(f"Error: {response.json().get('detail', 'Unknown error')}")
            
            except requests.exceptions.ConnectionError:
                st.error("Cannot connect to API. Make sure the backend is running on http://localhost:8000")
            except Exception as e:
                st.error(f"An error occurred: {str(e)}")

# Footer
st.markdown("---")
st.markdown(
    "<div style='text-align: center; color: gray;'>"
    "Submission by Vaishnav"
    "</div>",
    unsafe_allow_html=True
)
