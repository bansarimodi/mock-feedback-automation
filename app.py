import json
import re
from datetime import datetime, timezone

import streamlit as st
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build


SCOPES = [
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/documents"
]


def clean_text(text):
    return " ".join(str(text).strip().split())


def clean_file_name(text):
    text = clean_text(text)
    return re.sub(r'[\\/*?:"<>|]', "", text)


@st.cache_resource
def connect_to_google():
    token_details = json.loads(st.secrets["GOOGLE_OAUTH_TOKEN_JSON"])

    credentials = Credentials.from_authorized_user_info(
        token_details,
        scopes=SCOPES
    )

    if credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())

    drive_service = build("drive", "v3", credentials=credentials)
    docs_service = build("docs", "v1", credentials=credentials)

    return drive_service, docs_service


@st.cache_data(ttl=300)
def get_student_folders(parent_folder_id):
    drive_service, _ = connect_to_google()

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

    student_folders = {
        clean_text(folder["name"]): folder["id"]
        for folder in result.get("files", [])
    }

    return dict(sorted(student_folders.items()))


def build_feedback_text(feedback):
    return f"""DEA Mock Interview Feedback Form

Interview Details

Student Name: {feedback["student_name"]}
SME Name: {feedback["sme_name"]}
Interview Date: {feedback["interview_date"]}
Target Role: {feedback["target_role"]}
Mock Type: {feedback["mock_type"]}

Student Performance Evaluation

Strongest Areas:
{feedback["strongest_areas"]}

Technical Areas Need Improvement:
{feedback["technical_improvements"]}

Technical Competency Rating: {feedback["technical_rating"]}/10
Communication and Confidence Rating: {feedback["communication_rating"]}/10
Problem-Solving Rating: {feedback["problem_solving_rating"]}/10

Interview Readiness

Current Readiness Level: {feedback["readiness_level"]}
Recommend Applying for Jobs: {feedback["recommend_jobs"]}

Performance Summary and Next Steps

{feedback["summary_next_steps"]}

Created At: {datetime.now(timezone.utc).isoformat()}
"""


def create_google_doc(feedback, student_folder_id):
    drive_service, docs_service = connect_to_google()

    document_name = (
        f"{clean_file_name(feedback['student_name'])}_"
        f"{clean_file_name(feedback['mock_type'])}_"
        f"{clean_file_name(feedback['target_role'])}_"
        f"Mock_Feedback_"
        f"{clean_file_name(feedback['interview_date'])}"
    )

    file_metadata = {
        "name": document_name,
        "mimeType": "application/vnd.google-apps.document",
        "parents": [student_folder_id]
    }

    created_file = drive_service.files().create(
        body=file_metadata,
        fields="id, name, webViewLink",
        supportsAllDrives=True
    ).execute()

    document_id = created_file["id"]
    feedback_text = build_feedback_text(feedback)

    docs_service.documents().batchUpdate(
        documentId=document_id,
        body={
            "requests": [
                {
                    "insertText": {
                        "location": {"index": 1},
                        "text": feedback_text
                    }
                }
            ]
        }
    ).execute()

    return created_file


def validate_form(form_data):
    required_fields = {
        "Student Name": form_data["student_name"],
        "SME Name": form_data["sme_name"],
        "Strongest Areas": form_data["strongest_areas"],
        "Technical Improvements": form_data["technical_improvements"],
        "Summary and Next Steps": form_data["summary_next_steps"]
    }

    for field_name, field_value in required_fields.items():
        if not str(field_value).strip():
            st.error(f"Please fill: {field_name}")
            st.stop()

    if form_data["selected_mock_type"] == "Other" and not form_data["other_mock_type"].strip():
        st.error("Please mention the mock subject.")
        st.stop()


st.set_page_config(
    page_title="DEA Mock Interview Feedback",
    layout="centered"
)

st.title("DEA Mock Interview Feedback Form")

try:
    parent_folder_id = st.secrets["PARENT_FOLDER_ID"]
    student_folders = get_student_folders(parent_folder_id)

    if not student_folders:
        st.warning("No student folders found inside the parent folder.")
        st.stop()

except Exception as error:
    st.error(f"Google Drive connection error: {error}")
    st.stop()


if st.button("Refresh Student List"):
    st.cache_data.clear()
    st.rerun()


with st.form("feedback_form"):
    st.subheader("Interview Details")

    student_name = st.selectbox(
        "Student Name",
        options=list(student_folders.keys()),
        index=None,
        placeholder="Start typing student name..."
    )

    sme_name = st.text_input("SME Name")
    interview_date = st.date_input("Interview Date")

    target_role = st.selectbox(
        "Target Role",
        ["Data Engineer", "Data Analyst", "Analytics Engineer"]
    )

    selected_mock_type = st.selectbox(
        "Which Mock?",
        ["SQL", "Python", "DE Mock Interview", "Other"]
    )

    other_mock_type = ""
    if selected_mock_type == "Other":
        other_mock_type = st.text_input("Please mention the mock subject")

    st.subheader("Student Performance Evaluation")

    strongest_areas = st.text_area(
        "What were the student's strongest areas during the interview?"
    )

    technical_improvements = st.text_area(
        "What technical areas need improvement?"
    )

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

    summary_next_steps = st.text_area(
        "Brief summary of performance and next steps"
    )

    submitted = st.form_submit_button("Submit Feedback")


if submitted:
    try:
        form_data = {
            "student_name": student_name,
            "sme_name": clean_text(sme_name).title(),
            "interview_date": str(interview_date),
            "target_role": target_role,
            "selected_mock_type": selected_mock_type,
            "other_mock_type": other_mock_type,
            "strongest_areas": strongest_areas.strip(),
            "technical_improvements": technical_improvements.strip(),
            "technical_rating": technical_rating,
            "communication_rating": communication_rating,
            "problem_solving_rating": problem_solving_rating,
            "readiness_level": readiness_level,
            "recommend_jobs": recommend_jobs,
            "summary_next_steps": summary_next_steps.strip()
        }

        validate_form(form_data)

        mock_type = (
            clean_text(other_mock_type).title()
            if selected_mock_type == "Other"
            else selected_mock_type
        )

        feedback = {
            "student_name": student_name,
            "sme_name": form_data["sme_name"],
            "interview_date": form_data["interview_date"],
            "target_role": target_role,
            "mock_type": mock_type,
            "strongest_areas": form_data["strongest_areas"],
            "technical_improvements": form_data["technical_improvements"],
            "technical_rating": technical_rating,
            "communication_rating": communication_rating,
            "problem_solving_rating": problem_solving_rating,
            "readiness_level": readiness_level,
            "recommend_jobs": recommend_jobs,
            "summary_next_steps": form_data["summary_next_steps"]
        }

        student_folder_id = student_folders[student_name]

        with st.spinner("Creating Google Doc inside student's folder..."):
            created_document = create_google_doc(
                feedback,
                student_folder_id
            )

        st.success("Feedback Google Doc created successfully.")
        st.write("Student:", student_name)
        st.write("File:", created_document["name"])
        st.link_button("Open Google Doc", created_document["webViewLink"])

    except Exception as error:
        st.error(f"Error: {error}")