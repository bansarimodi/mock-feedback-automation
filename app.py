import json
import os
import re
from datetime import datetime

import streamlit as st
from docx import Document
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload


SCOPES = ["https://www.googleapis.com/auth/drive"]


def normalize_name(value):
    return " ".join(value.strip().split()).title()


def clean_filename(value):
    value = " ".join(value.strip().split())
    value = re.sub(r'[\\/*?:"<>|]', "", value)
    return value.replace(" ", "_")


def get_drive_service():
    service_account_json = json.loads(st.secrets["GOOGLE_SERVICE_ACCOUNT_JSON"])

    credentials = service_account.Credentials.from_service_account_info(
        service_account_json,
        scopes=SCOPES
    )

    return build("drive", "v3", credentials=credentials)


def find_student_folder(drive_service, student_name, parent_folder_id):
    query = (
        "mimeType = 'application/vnd.google-apps.folder' "
        "and trashed = false "
        f"and '{parent_folder_id}' in parents"
    )

    result = drive_service.files().list(
        q=query,
        fields="files(id, name)",
        supportsAllDrives=True,
        includeItemsFromAllDrives=True
    ).execute()

    target_name = student_name.lower()

    for folder in result.get("files", []):
        folder_name = " ".join(folder["name"].strip().split()).lower()
        if folder_name == target_name:
            return folder["id"]

    raise Exception(f"Student folder not found: {student_name}")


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


def upload_file_to_drive(drive_service, file_path, file_name, folder_id):
    metadata = {
        "name": file_name,
        "parents": [folder_id]
    }

    media = MediaFileUpload(
        file_path,
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        resumable=False
    )

    uploaded_file = drive_service.files().create(
        body=metadata,
        media_body=media,
        fields="id, name, webViewLink",
        supportsAllDrives=True
    ).execute()

    return uploaded_file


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
        if not student_first_name or not student_last_name or not sme_name:
            st.error("Please fill student name and SME name.")
            st.stop()

        student_name = f"{normalize_name(student_first_name)} {normalize_name(student_last_name)}"

        data = {
            "student_first_name": normalize_name(student_first_name),
            "student_last_name": normalize_name(student_last_name),
            "sme_name": normalize_name(sme_name),
            "interview_date": str(interview_date),
            "target_role": target_role,
            "strongest_areas": strongest_areas,
            "technical_improvements": technical_improvements,
            "technical_rating": technical_rating,
            "communication_rating": communication_rating,
            "problem_solving_rating": problem_solving_rating,
            "readiness_level": readiness_level,
            "recommend_jobs": recommend_jobs,
            "summary_next_steps": summary_next_steps
        }

        with st.spinner("Creating feedback document..."):
            drive_service = get_drive_service()
            parent_folder_id = st.secrets["PARENT_FOLDER_ID"]

            student_folder_id = find_student_folder(
                drive_service,
                student_name,
                parent_folder_id
            )

            file_path, file_name = create_feedback_docx(data, student_name)

            uploaded_file = upload_file_to_drive(
                drive_service,
                file_path,
                file_name,
                student_folder_id
            )

        st.success("Feedback document uploaded successfully.")
        st.write("Student:", student_name)
        st.write("File:", uploaded_file.get("name"))
        st.link_button("Open Uploaded File", uploaded_file.get("webViewLink"))

    except Exception as e:
        st.error(f"Error: {e}")