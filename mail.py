import os
import base64

from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/gmail.send"]

def authenticate_gmail():

    creds = None

    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file(
            "token.json", SCOPES
        )

    if not creds or not creds.valid:

        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())

        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                "credentials.json", SCOPES
            )

            creds = flow.run_local_server(port=0)

        with open("token.json", "w") as token:
            token.write(creds.to_json())

    service = build("gmail", "v1", credentials=creds)

    return service


def send_email(to_email, subject, body):

    service = authenticate_gmail()

    message = MIMEText(body)

    message["to"] = to_email
    message["subject"] = subject

    encoded_message = base64.urlsafe_b64encode(
        message.as_bytes()
    ).decode()

    create_message = {
        "raw": encoded_message
    }

    result = service.users().messages().send(
        userId="me",
        body=create_message
    ).execute()

    print("Email sent successfully!")
    print("Message ID:", result["id"])

    return result


if __name__ == "__main__":

    # send_email(
    #     to_email="atishayj288@gmail.com",
    #     subject="Testing Gmail API",
    #     body="Hello! This email was sent using Python and Gmail API."
    # )

    authenticate_gmail()