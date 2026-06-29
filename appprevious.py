import json
import re
from io import BytesIO
from datetime import datetime, timezone

import streamlit as st
from docx import Document
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload


GOOGLE_DRIVE_SCOPE = ["https://www.googleapis.com/auth/drive"]


def format_student_name(first_name, last_name):
    clean_first_name = " ".join(first_name.strip().split()).title()
    clean_last_name = " ".join(last_name.strip().split()).title()
    return f"{clean_first_name} {clean_last_name}"


def format_person_name(person_name):
    return " ".join(person_name.strip().split()).title()


def format_file_name(file_name_text):
    clean_text = " ".join(file_name_text.strip().split())
    clean_text = re.sub(r'[\\/*?:"<>|]', "", clean_text)
    return clean_text.replace(" ", "_")


def connect_to_google_drive():
    service_account_details = json.loads(st.secrets["GOOGLE_SERVICE_ACCOUNT_JSON"])

    google_credentials = service_account.Credentials.from_service_account_info(
        service_account_details,
        scopes=GOOGLE_DRIVE_SCOPE
    )

    return build("drive", "v3", credentials=google_credentials)


def find_student_folder(google_drive_service, student_name, parent_folder_id):
    folder_search_query = (
        "mimeType = 'application/vnd.google-apps.folder' "
        "and trashed = false "
        f"and '{parent_folder_id}' in parents"
    )

    search_result = google_drive_service.files().list(
        q=folder_search_query,
        fields="files(id, name)",
        supportsAllDrives=True,
        includeItemsFromAllDrives=True
    ).execute()

    student_name_to_find = student_name.lower()

    for student_folder in search_result.get("files", []):
        folder_name_in_drive = " ".join(student_folder["name"].strip().split()).lower()

        if folder_name_in_drive == student_name_to_find:
            return student_folder["id"]

    raise Exception(f"Student folder not found: {student_name}")


def create_feedback_document(feedback_details, student_name):
    word_file_name = (
        f"{format_file_name(student_name)}_"
        f"{format_file_name(feedback_details['mock_type'])}_"
        f"{format_file_name(feedback_details['target_role'])}_"
        f"Mock_Feedback_"
        f"{format_file_name(feedback_details['interview_date'])}_"
        f"{format_file_name(feedback_details['sme_name'])}.docx"
    )

    word_document = Document()

    word_document.add_heading("DEA Mock Interview Feedback Form", level=1)

    word_document.add_heading("Interview Details", level=2)
    word_document.add_paragraph(f"Student Name: {student_name}")
    word_document.add_paragraph(f"SME Name: {feedback_details['sme_name']}")
    word_document.add_paragraph(f"Interview Date: {feedback_details['interview_date']}")
    word_document.add_paragraph(f"Target Role: {feedback_details['target_role']}")
    word_document.add_paragraph(f"Mock Type: {feedback_details['mock_type']}")

    word_document.add_heading("Student Performance Evaluation", level=2)
    word_document.add_paragraph(f"Strongest Areas:\n{feedback_details['strongest_areas']}")
    word_document.add_paragraph(f"Technical Areas Need Improvement:\n{feedback_details['technical_improvements']}")
    word_document.add_paragraph(f"Technical Competency Rating: {feedback_details['technical_rating']}")
    word_document.add_paragraph(f"Communication and Confidence Rating: {feedback_details['communication_rating']}")
    word_document.add_paragraph(f"Problem-Solving Rating: {feedback_details['problem_solving_rating']}")

    word_document.add_heading("Interview Readiness", level=2)
    word_document.add_paragraph(f"Current Readiness Level: {feedback_details['readiness_level']}")
    word_document.add_paragraph(f"Recommend Applying for Jobs: {feedback_details['recommend_jobs']}")

    word_document.add_heading("Performance Summary and Next Steps", level=2)
    word_document.add_paragraph(feedback_details["summary_next_steps"])

    word_document.add_paragraph("")
    word_document.add_paragraph(
        f"Created At: {datetime.now(timezone.utc).isoformat()}"
    )

    word_file = BytesIO()
    word_document.save(word_file)
    word_file.seek(0)

    return word_file, word_file_name


def upload_document_to_drive(google_drive_service, word_file, word_file_name, student_folder_id):
    file_details = {
        "name": word_file_name,
        "parents": [student_folder_id]
    }

    word_file_upload = MediaIoBaseUpload(
        word_file,
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        resumable=False
    )

    uploaded_document = google_drive_service.files().create(
        body=file_details,
        media_body=word_file_upload,
        fields="id, name, webViewLink",
        supportsAllDrives=True
    ).execute()

    return uploaded_document


st.set_page_config(page_title="DEA Mock Interview Feedback", layout="centered")

st.title("DEA Mock Interview Feedback Form")

with st.form("feedback_form"):
    st.subheader("Interview Details")

    student_first_name = st.text_input("Student First Name")
    student_last_name = st.text_input("Student Last Name")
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

    other_mock_subject = ""
    if selected_mock_type == "Other":
        other_mock_subject = st.text_input("Please mention the mock subject")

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

    submit_feedback = st.form_submit_button("Submit Feedback")


if submit_feedback:
    try:
        if not student_first_name.strip():
            st.error("Please enter student first name.")
            st.stop()

        if not student_last_name.strip():
            st.error("Please enter student last name.")
            st.stop()

        if not sme_name.strip():
            st.error("Please enter SME name.")
            st.stop()

        if selected_mock_type == "Other" and not other_mock_subject.strip():
            st.error("Please mention the mock subject.")
            st.stop()

        if not strongest_areas.strip():
            st.error("Please enter strongest areas.")
            st.stop()

        if not technical_improvements.strip():
            st.error("Please enter technical improvement areas.")
            st.stop()

        if not summary_next_steps.strip():
            st.error("Please enter performance summary and next steps.")
            st.stop()

        student_name = format_student_name(student_first_name, student_last_name)

        mock_type = (
            format_person_name(other_mock_subject)
            if selected_mock_type == "Other"
            else selected_mock_type
        )

        feedback_details = {
            "student_first_name": format_person_name(student_first_name),
            "student_last_name": format_person_name(student_last_name),
            "sme_name": format_person_name(sme_name),
            "interview_date": str(interview_date),
            "target_role": target_role,
            "mock_type": mock_type,
            "strongest_areas": strongest_areas.strip(),
            "technical_improvements": technical_improvements.strip(),
            "technical_rating": technical_rating,
            "communication_rating": communication_rating,
            "problem_solving_rating": problem_solving_rating,
            "readiness_level": readiness_level,
            "recommend_jobs": recommend_jobs,
            "summary_next_steps": summary_next_steps.strip()
        }

        with st.spinner("Creating feedback document and uploading to Google Drive..."):
            google_drive_service = connect_to_google_drive()
            parent_folder_id = st.secrets["PARENT_FOLDER_ID"]

            student_folder_id = find_student_folder(
                google_drive_service,
                student_name,
                parent_folder_id
            )

            word_file, word_file_name = create_feedback_document(
                feedback_details,
                student_name
            )

            uploaded_document = upload_document_to_drive(
                google_drive_service,
                word_file,
                word_file_name,
                student_folder_id
            )

        st.success("Feedback document uploaded successfully.")
        st.write("Student:", student_name)
        st.write("Mock:", mock_type)
        st.write("File:", uploaded_document.get("name"))
        st.link_button("Open Uploaded File", uploaded_document.get("webViewLink"))

    except Exception as error:
        st.error(f"Error: {error}")