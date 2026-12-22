"""Structured-output schemas shared by both LLM providers.

Field order matters: evidence and reasoning come before each score so the model justifies first.
Numeric ranges are stated in descriptions and enforced in code (clamped), never by the schema,
so a slightly out-of-range value can't make a whole (paid) response fail validation.
"""

from typing import Literal

from pydantic import BaseModel, Field

MistakeCategory = Literal[
    "grammar", "vocabulary", "word_choice", "spelling", "punctuation", "coherence",
    "register", "task", "pronunciation", "fluency",
]


# ---------------- grading ----------------

class DimensionScore(BaseModel):
    evidence: list[str] = Field(description="2-4 short verbatim quotes from the response that justify the score.")
    reasoning: str = Field(description="Compare the response with the level descriptors; say why it is this level and not one higher.")
    score: int = Field(description="CELPIP level, an integer from 1 to 12.")
    next_level_tip: str = Field(description="One concrete, specific change that would raise this dimension by one level.")


class RequirementCheck(BaseModel):
    requirement: str
    addressed: Literal["fully", "partially", "no"]
    note: str = Field(description="Where/how it was addressed, or what is missing.")


class Mistake(BaseModel):
    quote: str = Field(description="The exact erroneous words copied from the response.")
    category: MistakeCategory
    fix: str = Field(description="The corrected version.")
    why: str = Field(description="A short explanation of the rule or reason.")
    impact: Literal["high", "medium", "low"] = Field(description=(
        "How much fixing this would raise the score. high: a rater would weigh it heavily (it blurs the meaning, "
        "breaks the register or the task, or is an error pattern that repeats). medium: clearly noticeable, but the "
        "meaning stays clear. low: a one-off slip (a typo, a small punctuation or article slip) that alone rarely "
        "changes a level."))


class WritingGrade(BaseModel):
    requirements_check: list[RequirementCheck]
    content_coherence: DimensionScore
    vocabulary: DimensionScore
    readability: DimensionScore
    task_fulfillment: DimensionScore
    mistakes: list[Mistake] = Field(description="Every language error found, most important first (max 25).")
    strengths: list[str]
    model_answer: str = Field(description="A level 11-12 version (170-195 words) that keeps the test-taker's own ideas and stance.")


class SpeakingGrade(BaseModel):
    requirements_check: list[RequirementCheck]
    content_coherence: DimensionScore
    vocabulary: DimensionScore
    listenability: DimensionScore
    task_fulfillment: DimensionScore
    mistakes: list[Mistake] = Field(description="Language errors heard in the transcript, most important first (max 20).")
    strengths: list[str]
    model_answer: str = Field(description="A level 11-12 spoken answer that fits the time limit and keeps the speaker's ideas.")


# ---------------- generated tasks ----------------

class WritingTaskGen(BaseModel):
    title: str
    scenario: str = Field(description="The situation, 2-4 sentences, as shown to the test-taker.")
    recipient: str = Field(description="Who the email is to (Task 1) or 'Survey' (Task 2).")
    formality: Literal["formal", "semi-formal", "informal"]
    instructions: str = Field(description="The full task instructions exactly as the test-taker sees them.")
    requirements: list[str] = Field(description="The specific points the response must cover (3 for Task 1).")
    option_a: str = Field(description="Task 2 only: Option A with 1-2 sentences of detail. Empty string for Task 1.")
    option_b: str = Field(description="Task 2 only: Option B with 1-2 sentences of detail. Empty string for Task 1.")


class OptionCard(BaseModel):
    name: str
    details: list[str] = Field(description="3-4 short facts (price, size, location, features...).")


class SpeakingTaskGen(BaseModel):
    title: str
    instructions: str = Field(description="The task instructions exactly as the test-taker sees/hears them.")
    requirements: list[str] = Field(description="What a complete answer must do.")
    scene_description: str = Field(description="Tasks 3, 4, 8: a detailed visual description of the picture (people, objects, actions, setting). Empty otherwise.")
    options: list[OptionCard] = Field(description="Task 5: exactly 2 options to choose from. Task 6: exactly 2 choices. Empty otherwise.")
    third_option: OptionCard | None = Field(description="Task 5 only: the option the family member prefers. Null otherwise.")


# ---------------- reading / listening ----------------

class Question(BaseModel):
    id: str = Field(description="Short id such as q1, q2 ...")
    passage_id: str = Field(description="Reading: the passage containing the answer. Listening: the segment id.")
    blank: bool = Field(description="True if this question is an inline blank marked [[id]] inside a passage.")
    prompt: str = Field(description="The question text. For inline blanks, a short label like 'Blank 7'.")
    options: list[str] = Field(description="3-5 answer options.")
    answer_index: int = Field(description="0-based index of the correct option.")
    evidence_quote: str = Field(description="A short verbatim quote (5-25 words) from the passage/transcript proving the answer. Empty only when the answer is 'not given'.")
    explanation: str


class Diagram(BaseModel):
    title: str
    columns: list[str]
    rows: list[list[str]]
    notes: list[str]


class Passage(BaseModel):
    id: str = Field(description="p1, p2 ...")
    label: str = Field(description="Heading shown above the passage, e.g. 'Email from Sarah' or 'Paragraph A'.")
    text: str = Field(description="The passage. Inline blanks appear as [[q7]] markers.")
    diagram: Diagram | None = Field(description="Only for Reading Part 2's diagram passage; null otherwise.")


class ReadingSet(BaseModel):
    title: str
    instructions: str
    passages: list[Passage]
    questions: list[Question]


class Speaker(BaseModel):
    id: str = Field(description="Short id: A, B, C or N for a narrator.")
    name: str
    gender: Literal["female", "male"]
    role: str


class Line(BaseModel):
    speaker: str = Field(description="Speaker id.")
    text: str


class Segment(BaseModel):
    id: str = Field(description="seg1, seg2 ...")
    label: str
    lines: list[Line]


class ListeningSet(BaseModel):
    title: str
    context: str = Field(description="What the test-taker is told before listening, e.g. 'You will hear a conversation between ...'.")
    scene_description: str = Field(description="Part 5 only: what the video would show. Empty otherwise.")
    speakers: list[Speaker]
    segments: list[Segment]
    questions: list[Question]


class SolverAnswer(BaseModel):
    id: str
    answer_index: int
    confident: bool


class SolverResult(BaseModel):
    answers: list[SolverAnswer]


class SceneSVG(BaseModel):
    svg: str = Field(description="A complete, self-contained <svg> document (viewBox 0 0 800 500), no scripts, no external references.")


class DrillCheck(BaseModel):
    correct: bool
    feedback: str
    better_version: str
