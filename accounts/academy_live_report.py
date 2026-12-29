"""Read-only export of one archived live training."""
from collections import defaultdict
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, TableStyle

from legacydb import models
from .academy_home_labels import plain_text
from .academy_live_training import ASSESSMENTS

INK = "#123525"
GREEN = "#367346"


def archive_pdf(event, session, zone):
    stream = BytesIO()
    doc = SimpleDocTemplate(stream, pagesize=A4, title=session["title"], leftMargin=38,
                            rightMargin=38, topMargin=54, bottomMargin=46)
    font = "Helvetica"
    for path in ("C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if Path(path).exists():
            font = "TrainingText"
            if font not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(font, path))
            break
    story = []

    def para(value, size=10, color=INK, heading=False):
        style = ParagraphStyle("text", fontName=font, fontSize=size, leading=size * 1.4,
                               textColor=colors.HexColor(color), spaceBefore=12 if heading else 0,
                               spaceAfter=5 if size >= 10 else 0)
        return Paragraph(escape(str(value)).replace("\n", "<br/>"), style)

    def heading(text):
        story.append(para(text, 14, GREEN, True))

    def table(headers, widths, rows):
        cells = [[para(label, 9, "#ffffff") for label in headers]]
        cells.extend([para(value if value not in ("", None) else "-", 8.5) for value in row] for row in rows)
        if len(cells) == 1:
            story.append(para("No records."))
            return
        story.append(LongTable(cells, colWidths=widths, repeatRows=1, splitInRow=1, style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(INK)),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#edf4ec"), colors.white]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ])))

    def frame(canvas, document):
        canvas.setFillColor(colors.HexColor(GREEN))
        canvas.setFont("Helvetica-Bold", 9)
        canvas.drawString(44, 811, "LIVE TRAINING   /   ARCHIVED")
        canvas.drawRightString(551, 811, f"SESSION {event.pk}")
        canvas.setFont("Helvetica", 8)
        canvas.drawString(44, 26, f"Confidential    |    Times in {zone}")
        canvas.drawRightString(551, 26, f"Page {document.page}")

    story.append(para(session["title"], 21))
    story.append(para("   |   ".join(filter(None, [session["date"], session["time"], session["duration"],
                                                 session["locationType"], session["location"]]))))
    grade = f"{session['passingGrade']}%" if session["passingGrade"] is not None else "-"
    story.append(para(f"Trainer: {session['trainer'] or '-'}     Group: {session['group'] or '-'}     Passing grade: {grade}"))
    if session["description"]:
        story.append(para(session["description"]))
    people = session["participants"]
    heading(f"Attendance     {sum(bool(p['arrival']) for p in people)} attended / {len(people)} listed")
    table(["Participant", "Role", "Invitation", "Check-in", "Check-out"], [137, 57, 76, 116, 116],
          ([p[key] for key in ("name", "role", "response", "arrival", "departure")] for p in people))
    history = models.EventQuizHistory.objects.filter(event_id=event.pk).order_by("created", "pk")
    feedback = models.EventFeedback.objects.filter(event_id=event.pk).order_by("date", "pk")
    ids = set(history.filter(is_guest=0).values_list("user_id", flat=True))
    ids.update(feedback.filter(type="insider").values_list("user_id", flat=True))
    users = {pk: " ".join(filter(None, (first, last))) for pk, first, last in models.Users.objects.filter(
        pk__in=ids).values_list("pk", "first_name", "last_name")}
    guests = {row.pk: " ".join(filter(None, (row.first_name, row.last_name))) or row.email
              for row in models.EventAttendanceNonUser.objects.filter(event_id=event.pk)}
    heading("Feedback")
    table(["Participant", "Rating", "Comment"], [137, 55, 310],
          (((guests if row.type == "outsider" else users).get(row.user_id) or f"Participant {row.user_id}",
            row.rating, plain_text(row.comment)) for row in feedback))

    labels = {kind: label for _, kind, label in ASSESSMENTS}
    questions = models.EventQuestions.objects.filter(event_id=event.sub_event_id or event.pk).order_by("question_type", "pk")
    options = defaultdict(list)
    for option in models.EventQuestionsAnswers.objects.filter(question_id__in=questions.values("pk"), deleted=0).order_by("pk"):
        options[option.question_id].append(option)
    heading("Assessments")
    for question in questions:
        story.append(para(f"{labels.get(question.question_type, 'Question')} #{question.pk}   {plain_text(question.question_text)}"))
        for choice in options[question.pk]:
            story.append(para(f"#{choice.pk}   {plain_text(choice.answer_text)}" + ("   (correct)" if choice.answer_validity else ""), 9))
    if not questions:
        story.append(para("No assessment questions recorded."))

    answers = defaultdict(list)
    for attempt, question, answer in models.UsersEventQuestionAnswers.objects.filter(
            event_quiz_history_id__in=history.values("pk")).order_by("pk").values_list("event_quiz_history_id", "question_id", "answer_id"):
        answers[attempt].append(f"Q{question}: {answer}")
    heading("Assessment results")
    for attempt in history:
        name = (guests if attempt.is_guest else users).get(attempt.user_id) or f"Participant {attempt.user_id}"
        when = timezone.localtime(attempt.created, zone).strftime("%d %b %Y %H:%M") if attempt.created else ""
        score = attempt.score if attempt.score is not None else "-"
        story.append(para(f"{name}   |   {labels.get(attempt.question_type, 'Quiz')}   |   {score}   {attempt.status or ''}   {when}"))
        if answers[attempt.pk]:
            story.append(para("Selected answer IDs: " + ", ".join(answers[attempt.pk]), 9))
    if not history:
        story.append(para("No results recorded."))
    if session["attachments"] or session["recordings"]:
        heading("Files and recordings")
        story.append(para(f"{len(session['attachments'])} attachments and {len(session['recordings'])} recordings. Open the archived session to access these files."))
    doc.build(story, onFirstPage=frame, onLaterPages=frame)
    stream.seek(0)
    return stream
