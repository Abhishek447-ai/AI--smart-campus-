import os
import json
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()


def get_api_key():
    key = os.getenv("AI_API_KEY")
    if not key or "your_gemini_api_key_here" in key or key.strip() == "":
        return None
    return key.strip()


def call_gemini_json(prompt: str) -> dict:
    key = get_api_key()
    if not key:
        raise ValueError("AI API key is not configured. Please add AI_API_KEY to backend/.env.")

    try:
        genai.configure(api_key=key)
        model = genai.GenerativeModel('gemini-2.5-flash')
        full_prompt = f"{prompt}\n\nIMPORTANT: Return ONLY a valid JSON object. Do NOT wrap it in markdown fences (like ```json) or add any extra conversational text."

        response = model.generate_content(full_prompt)
        text = response.text.strip()

        if text.startswith("```"):
            lines = text.split("\n")
            if lines[0].startswith("```json") or lines[0] == "```":
                lines = lines[1:]
            if lines[-1] == "```":
                lines = lines[:-1]
            text = "\n".join(lines).strip()

        return json.loads(text)
    except json.JSONDecodeError as jde:
        print(f"Gemini JSON Parsing Error. Raw output: {response.text}. Error: {jde}")
        raise RuntimeError("AI service returned an invalid response format. Please try again.")
    except Exception as e:
        print(f"Gemini API error occurred: {e}")
        raise RuntimeError("AI service is temporarily unavailable. Please try again later.")


def fallback_risk_analysis(context: dict) -> dict:
    att = context.get("overall_attendance", 0)
    marks = context.get("avg_marks", 0)
    assign = context.get("assignment_completion", 100)

    reasons = []
    score = 15

    if att < 65:
        score += 40
        reasons.append(f"Overall attendance is critically low at {att}% (below 65% threshold).")
    elif att < 75:
        score += 25
        reasons.append(f"Overall attendance is {att}%, slightly below the 75% target.")
    else:
        reasons.append(f"Strong attendance record at {att}%.")

    if marks < 50:
        score += 40
        reasons.append(f"Average exam marks are {marks}% (below 50% passing benchmark).")
    elif marks < 60:
        score += 20
        reasons.append(f"Average exam marks are {marks}%, leaving room for improvement.")
    else:
        reasons.append(f"Solid academic performance with {marks}% average marks.")

    if assign < 70:
        score += 10
        reasons.append(f"Assignment completion is at {assign}%.")

    score = min(100, score)
    if att < 65 or marks < 50 or score >= 65:
        level = "HIGH"
        rec = "Schedule an immediate faculty mentoring session, prioritize missed labs/lectures, and focus on core weak subjects."
    elif att < 75 or marks < 60 or score >= 40:
        level = "MEDIUM"
        rec = "Maintain regular class attendance above 75% and dedicate 2 extra hours/week to practice tests in lower-scoring subjects."
    else:
        level = "LOW"
        rec = "Keep up the consistent attendance and assignment submissions; consider advanced practice problems."

    return {
        "risk_level": level,
        "risk_score": score,
        "reasons": reasons,
        "recommendation": rec,
    }


def fallback_study_recommendation(context: dict) -> dict:
    marks_list = context.get("marks_by_subject", [])
    att_list = context.get("attendance_by_subject", [])

    weak = [m["subject"] for m in marks_list if m.get("percentage", 100) < 65]
    if not weak and marks_list:
        sorted_m = sorted(marks_list, key=lambda x: x.get("percentage", 100))
        weak = [sorted_m[0]["subject"]]
    if not weak:
        weak = ["Core Curriculum Review"]

    low_att = [a["subject"] for a in att_list if a.get("percentage", 100) < 75]
    priorities = [f"Priority {i+1}: Revise key concepts and past papers for {sub}" for i, sub in enumerate(weak[:3])]
    if low_att:
        priorities.append(f"Attendance Focus: Ensure regular attendance in {', '.join(low_att[:2])}")

    avg = context.get("avg_marks", 70)
    hours = 18 if avg < 55 else (14 if avg < 75 else 10)

    return {
        "weak_subjects": weak,
        "priorities": priorities,
        "study_hours": hours,
        "tips": [
            "Use 45-minute focused study blocks with 10-minute breaks (Pomodoro technique).",
            "Solve at least 5 practice questions per topic after reviewing lecture notes.",
            "Complete pending assignments early to reinforce concepts before exams.",
        ],
    }


def fallback_question_generator(subject: str, topic: str, difficulty: str, count: int, q_type: str) -> dict:
    templates = [
        ("Which core principle best describes {topic} in {subject}?", ["A) Normalization & Integrity", "B) Unstructured Redundancy", "C) Random File Access", "D) Static Allocation"], "A) Normalization & Integrity"),
        ("What is a primary advantage of applying {topic} in {subject}?", ["A) Higher data consistency", "B) Increased latency", "C) Manual indexing only", "D) Loss of ACID properties"], "A) Higher data consistency"),
        ("In {subject}, which scenario most directly requires {topic}?", ["A) Concurrent multi-user transactions", "B) Offline static text files", "C) Single-variable printing", "D) Hardware BIOS boot"], "A) Concurrent multi-user transactions"),
        ("Which metric is most important when evaluating {topic} in {subject}?", ["A) Time & space efficiency", "B) Screen brightness", "C) Cable length", "D) Font size"], "A) Time & space efficiency"),
        ("What common pitfall should be avoided when implementing {topic}?", ["A) Ignoring edge cases and constraints", "B) Using proper indexing", "C) Validating inputs", "D) Following standard schemas"], "A) Ignoring edge cases and constraints"),
    ]

    questions = []
    for i in range(max(1, min(count, 10))):
        t_q, t_opts, t_ans = templates[i % len(templates)]
        resolved_type = "MCQ" if q_type in ("MCQ", "Mixed") and (q_type == "MCQ" or i % 2 == 0) else (q_type if q_type != "Mixed" else "Short Answer")
        if resolved_type == "MCQ":
            questions.append({
                "number": i + 1,
                "type": "MCQ",
                "question": t_q.format(topic=topic, subject=subject),
                "options": t_opts,
                "answer": t_ans,
                "marks": 2 if difficulty.lower() == "easy" else 3,
            })
        else:
            questions.append({
                "number": i + 1,
                "type": resolved_type,
                "question": f"Explain {topic} in the context of {subject} with a practical example ({difficulty} level).",
                "options": [],
                "answer": f"Define {topic}, explain its workflow in {subject}, and provide one real-world use case.",
                "marks": 5 if difficulty.lower() != "easy" else 3,
            })

    return {
        "subject": subject,
        "topic": topic,
        "difficulty": difficulty,
        "questions": questions,
        "disclaimer": "These questions were generated using the built-in Smart Campus AI engine and should be reviewed by faculty before use.",
    }
