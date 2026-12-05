import os
import base64
import html
import re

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

    return build("gmail", "v1", credentials=creds)


def _inline_format(text: str) -> str:
    text = html.escape(text)

    # Bold text
    text = re.sub(
        r"\*\*(.+?)\*\*",
        r"<strong>\1</strong>",
        text
    )

    # Inline code
    text = re.sub(
        r"`(.+?)`",
        r"<code>\1</code>",
        text
    )

    return text


def _body_to_html(body: str) -> str:
    lines = body.splitlines()
    output = []

    in_list = False
    list_type = None

    def close_list():
        nonlocal in_list, list_type

        if in_list:
            output.append(f"</{list_type}>")
            in_list = False
            list_type = None

    for raw_line in lines:
        line = raw_line.strip()

        if not line:
            close_list()
            continue

        heading = re.match(r"^(#{1,3})\s+(.+)$", line)

        if heading:
            close_list()
            level = len(heading.group(1))
            output.append(
                f"<h{level}>{_inline_format(heading.group(2))}</h{level}>"
            )
            continue

        unordered = re.match(r"^[-*•]\s+(.+)$", line)
        ordered = re.match(r"^\d+[.)]\s+(.+)$", line)

        # Numbered section headings should be rendered as headings,
        # not as individual ordered lists.
        numbered_heading = re.match(r"^\d+[.)]\s+(.+)$", line)

        if numbered_heading and not line.rstrip().endswith((".", "!", "?", ":")):
            close_list()
            output.append(
                f"<h2>{_inline_format(numbered_heading.group(1))}</h2>"
            )
            continue

        if unordered or ordered:
            current_type = "ul" if unordered else "ol"

            if not in_list or list_type != current_type:
                close_list()
                output.append(f"<{current_type}>")
                in_list = True
                list_type = current_type

            item = unordered.group(1) if unordered else ordered.group(1)

            output.append(
                f"<li>{_inline_format(item)}</li>"
            )
            continue

        close_list()
        output.append(
            f"<p>{_inline_format(line)}</p>"
        )

    close_list()

    return "\n".join(output)


def _build_html_email(subject: str, body: str, company_name: str = "Crackers") -> str:
    content = _body_to_html(body)

    title = html.escape(subject)
    brand_name = html.escape(company_name or "Support")

    return f"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
</head>

<body style="
    margin:0;
    padding:32px 12px;
    background-color:#f4f5f7;
    font-family:Arial,Helvetica,sans-serif;
    color:#252a34;
">

<table role="presentation" width="100%" cellspacing="0"
       cellpadding="0" border="0">
<tr>
<td align="center">

<table role="presentation" width="100%" cellspacing="0"
       cellpadding="0" border="0"
       style="max-width:680px;background:#ffffff;
              border-radius:12px;overflow:hidden;">

    <!-- Header -->
    <tr>
        <td style="
            background:#202631;
            padding:30px 36px;
            color:#ffffff;
        ">
            <div style="
                font-size:25px;
                font-weight:700;
                letter-spacing:-0.5px;
            ">
                {brand_name}
            </div>

            <div style="
                margin-top:9px;
                font-size:12px;
                letter-spacing:1.5px;
                text-transform:uppercase;
                color:#c2c9d3;
            ">
                Internal Support Escalation
            </div>
        </td>
    </tr>

    <!-- Title -->
    <tr>
        <td style="padding:32px 36px 20px;">
            <span style="
                display:inline-block;
                padding:6px 11px;
                background:#fff1e8;
                color:#b45309;
                border-radius:20px;
                font-size:11px;
                font-weight:700;
                letter-spacing:0.7px;
                text-transform:uppercase;
            ">
                Escalated
            </span>

            <h1 style="
                margin:18px 0 8px;
                font-size:24px;
                line-height:1.35;
                color:#202631;
            ">
                {title}
            </h1>

            <p style="
                margin:0;
                font-size:13px;
                line-height:1.6;
                color:#737b89;
            ">
                This case requires attention from the relevant
                support team.
            </p>
        </td>
    </tr>

    <!-- Main Content -->
    <tr>
        <td class="email-content" style="
            padding:12px 36px 36px;
            font-size:14px;
            line-height:1.75;
            color:#424957;
        ">

            <style>
                .email-content h1,
                .email-content h2,
                .email-content h3 {{
                    "color":#202631;
                    line-height:1.4;
                }}

                .email-content h1 {{
                    "font-size":21px;
                    margin:24px 0 12px;
                }}

                .email-content h2 {{
                    "font-size":18px;
                    margin:24px 0 10px;
                    padding-bottom:9px;
                    border-bottom:1px solid #e9edf2;
                }}

                .email-content h3 {{
                    "font-size":15px;
                    margin:20px 0 8px;
                }}

                .email-content p {{
                    "margin":0 0 13px;
                }}

                .email-content ul,
                .email-content ol {{
                    "margin":8px 0 18px;
                    padding-left:23px;
                }}

                .email-content li {{
                    "padding-left":4px;
                    margin-bottom:7px;
                }}

                .email-content strong {{
                    "color":#202631;
                }}

                .email-content code {{
                    "background":#f1f3f6;
                    padding:2px 5px;
                    border-radius:4px;
                    "font-size":12px;
                }}
            </style>

            {content}

        </td>
    </tr>

    <!-- Footer -->
    <tr>
        <td style="
            padding:22px 36px;
            background:#f8f9fb;
            border-top:1px solid #e9edf2;
        ">
            <p style="
                margin:0 0 7px;
                font-size:13px;
                font-weight:700;
                color:#303744;
            ">
                {brand_name} Support
            </p>

            <p style="
                margin:0;
                font-size:11px;
                line-height:1.6;
                color:#858d99;
            ">
                Internal communication. This email contains
                customer-support information intended for the
                designated support team.
            </p>
        </td>
    </tr>

</table>

</td>
</tr>
</table>

</body>
</html>
"""


def send_email(to_email, subject, body, company_name: str = "Crackers"):
    service = authenticate_gmail()

    message = MIMEMultipart("alternative")

    message["to"] = to_email
    message["subject"] = subject

    # Plain-text fallback
    message.attach(MIMEText(body, "plain", "utf-8"))

    # Styled HTML version
    html_body = _build_html_email(subject, body, company_name=company_name)
    message.attach(MIMEText(html_body, "html", "utf-8"))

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
    authenticate_gmail()