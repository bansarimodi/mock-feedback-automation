import os
import re
from datetime import datetime

import streamlit as st
from docx import Document


def normalize_name(value):
    return " ".join(value.strip().split()).title()


def clean_filename(value):
    value = " ".join(value.strip().split())
    value = re.sub(r'[\\/*?:"<>|]', "", value)
    return value.replace(" ", "_")


def create_feedback_docx(data, student_name):
    os.makedirs("output", exist_ok=True)

    file_name = (
        f"{clean_filename(student_name)}_"
        f"{clean_filename(data['target_role'])}_"
        f"Mock_Feedback_"
        f"{clean_filename(data['interview_date'])}_"
        f"{clean_filename(data['sme_name'])}.docx"
    )

    file_path = os.path.join("output", file_name)

    doc = Document()
    doc.add_heading("DEA Mock Interview Feedback Form", level=1)

    doc.add_heading("Interview Details", level=2)
    doc.add_paragraph(f"Student Name: {student_name}")
    doc.add_paragraph(f"SME Name: {data['sme_name']}")
    doc.add_paragraph(f"Interview Date: {data['interview_date']}")
    doc.add_paragraph(f"Target Role: {data['target_role']}")

    doc.add_heading("Student Performance Evaluation", level=2)
    doc.add_paragraph(f"Strongest Areas:\n{data['strongest_areas']}")
    doc.add_paragraph(f"Technical Areas Need Improvement:\n{data['technical_improvements']}")
    doc.add_paragraph(f"Technical Competency Rating: {data['technical_rating']}")
    doc.add_paragraph(f"Communication and Confidence Rating: {data['communication_rating']}")
    doc.add_paragraph(f"Problem-Solving Rating: {data['problem_solving_rating']}")

    doc.add_heading("Interview Readiness", level=2)
    doc.add_paragraph(f"Current Readiness Level: {data['readiness_level']}")
    doc.add_paragraph(f"Recommend Applying for Jobs: {data['recommend_jobs']}")

    doc.add_heading("Performance Summary and Next Steps", level=2)
    doc.add_paragraph(data["summary_next_steps"])

    doc.add_paragraph("")
    doc.add_paragraph(f"Created At: {datetime.utcnow().isoformat()} UTC")

    doc.save(file_path)

    return file_path, file_name


st.set_page_config(page_title="DEA Mock Interview Feedback", layout="centered")

st.title("DEA Mock Interview Feedback Form")

with st.form("feedback_form"):
    st.subheader("Interview Details")

    col1, col2 = st.columns(2)

    with col1:
        student_first_name = st.text_input("Student First Name")

    with col2:
        student_last_name = st.text_input("Student Last Name")

    sme_name = st.text_input("SME Name")
    interview_date = st.date_input("Interview Date")

    target_role = st.selectbox(
        "Target Role",
        ["Data Engineer", "Data Analyst", "Analytics Engineer"]
    )

    st.subheader("Student Performance Evaluation")

    strongest_areas = st.text_area("What were the student's strongest areas during the interview?")
    technical_improvements = st.text_area("What technical areas need improvement?")

    technical_rating = st.slider("Technical Competency Rating", 1, 10, 5)
    communication_rating = st.slider("Communication and Confidence Rating", 1, 10, 5)
    problem_solving_rating = st.slider("Problem-Solving Rating", 1, 10, 5)

    st.subheader("Interview Readiness")

    readiness_level = st.radio(
        "Current Readiness Level",
        ["Interview Ready", "Ready with Minor Improvements", "Not Yet Ready"]
    )

    recommend_jobs = st.radio(
        "Would you recommend the student actively start applying for jobs?",
        ["Yes", "Yes, after minor improvements", "No"]
    )

    summary_next_steps = st.text_area("Brief summary of performance and next steps")

    submitted = st.form_submit_button("Submit Feedback")


if submitted:
    try:
        required_text_fields = {
            "Student First Name": student_first_name,
            "Student Last Name": student_last_name,
            "SME Name": sme_name,
            "Strongest Areas": strongest_areas,
            "Technical Improvements": technical_improvements,
            "Summary and Next Steps": summary_next_steps
        }

        for field_name, field_value in required_text_fields.items():
            if not field_value or not field_value.strip():
                st.error(f"Please fill: {field_name}")
                st.stop()

        student_name = f"{normalize_name(student_first_name)} {normalize_name(student_last_name)}"

        data = {
            "student_first_name": normalize_name(student_first_name),
            "student_last_name": normalize_name(student_last_name),
            "sme_name": normalize_name(sme_name),
            "interview_date": str(interview_date),
            "target_role": target_role,
            "strongest_areas": strongest_areas.strip(),
            "technical_improvements": technical_improvements.strip(),
            "technical_rating": technical_rating,
            "communication_rating": communication_rating,
            "problem_solving_rating": problem_solving_rating,
            "readiness_level": readiness_level,
            "recommend_jobs": recommend_jobs,
            "summary_next_steps": summary_next_steps.strip()
        }

        with st.spinner("Creating feedback document..."):
            file_path, file_name = create_feedback_docx(data, student_name)

        st.success("Feedback Word document created successfully.")
        st.write("Student:", student_name)
        st.write("File:", file_name)

        with open(file_path, "rb") as file:
            st.download_button(
                label="Download Feedback Document",
                data=file,
                file_name=file_name,
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            )

    except Exception as e:
        st.error(f"Error: {e}")