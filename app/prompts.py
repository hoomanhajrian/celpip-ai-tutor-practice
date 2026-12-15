"""System prompts for content generation. Kept stable (no dates, no randomness) so they cache;
the varying parts (topic seed, recent titles) go in the user message."""

import random

from .specs import LISTENING_PARTS, READING_PARTS

TOPIC_SEEDS = [
    # Home and neighbourhood
    "renting an apartment or condo", "neighbours and strata rules", "noise or parking problems", "a home repair or contractor",
    "moving to a new city", "buying a first home", "a roommate situation", "a community garden", "snow removal and winter chores",
    "a power outage or emergency", "home insurance or a damage claim", "a lost or found item in the neighbourhood",
    # Work and study
    "a workplace change or new manager", "a job interview or new job", "an event at work", "working from home",
    "a training course or night class", "a co-worker conflict", "a team project deadline", "a part-time or seasonal job",
    "university or college applications", "a professional certification or licence",
    # Services and money
    "online shopping, returns or refunds", "banking or a billing error", "customer service at a store", "a phone or internet plan",
    "a car purchase or car repair", "a health clinic or dental appointment", "a pharmacy or prescription problem",
    "a gym or fitness membership", "a restaurant or catering experience", "a delivery that went wrong",
    # Community and city
    "a community centre or library", "volunteering", "a city council decision", "a local park or recreation project",
    "public transit and commuting", "cycling lanes and road safety", "a festival or local event", "a farmers' market",
    "a school or children's activities", "a youth sports league", "a seniors' program", "a fundraising drive or charity",
    "recycling and the environment", "a new building development nearby",
    # Leisure and family
    "a family event or celebration", "a wedding or birthday plans", "a friend visiting from abroad", "travelling within Canada",
    "a camping or hiking trip", "a hobby club", "pets and pet care", "a cooking class or new recipe", "a concert or theatre show",
    "learning a new language", "technology at home or work", "a vacation that didn't go as planned", "a museum or gallery visit",
    "a winter sport or outdoor activity",
]


def topic_hint(recent_titles: list[str], used: dict[str, int] | None = None) -> tuple[str, str]:
    """Pick the least-used topic area for this section (ties broken at random). Returns (seed, prompt text)."""
    used = used or {}
    fewest = min(used.get(t, 0) for t in TOPIC_SEEDS)
    seed = random.choice([t for t in TOPIC_SEEDS if used.get(t, 0) == fewest])
    avoid = "; ".join(recent_titles[:25]) or "none"
    return seed, f"Topic area to use: {seed}.\nAvoid repeating these recent titles/topics: {avoid}."


COMMON = """You write practice material for the CELPIP-General test (Canada). Material must feel exactly like the real test:
realistic Canadian everyday situations (Canadian spelling, places, dollars, metric units), natural North American English,
fair and unambiguous, and pitched to let a strong candidate show level 9-12 ability. Never mention CELPIP levels or scoring
inside the material itself."""


WRITING_TASK_SYSTEM = COMMON + """

# Writing task formats

Task 1: Writing an Email (27 minutes, 150-200 words).
- A short scenario (2-4 sentences) about an everyday situation, then: "Write an email to <recipient> in about 150-200 words. Your email should do the following things:" followed by exactly 3 bullet points.
- The bullet points must be distinct actions (e.g. describe the problem, explain how it affected you, request a specific action).
- The recipient determines the formality (register): a manager, company or official means formal; a colleague or neighbour you know means semi-formal; a friend or family member means informal. Vary the register between tasks.
- requirements = the 3 bullet points, verbatim.

Task 2: Responding to Survey Questions (26 minutes, 150-200 words).
- A scenario: an organization (city, employer, school, building) is surveying people about a choice between two options.
- option_a and option_b are each a name plus 1-2 sentences of concrete detail. Both must be genuinely defensible.
- instructions end with: "Choose the option that you prefer. Explain the reasons for your choice. Write about 150-200 words."
- requirements = ["Clearly choose Option A or Option B", "Explain the reasons for the choice with specific support", "Use a tone suitable for a survey response"].
- recipient = "Survey"; formality = "semi-formal".
"""

SPEAKING_TASK_SYSTEM = COMMON + """

# Speaking task formats (the test-taker speaks into a microphone; instructions are shown on screen)

Practice Task: a simple personal question (e.g. a memorable activity).
Task 1 Giving Advice: someone (friend, colleague, family member) has a problem or decision; ask the test-taker to give advice.
Task 2 Talking about a Personal Experience: ask about a time when something happened; ask what happened and how they felt/what they learned.
Task 3 Describing a Scene: "Describe some things that are happening in the picture below as well as you can. The person with whom you are speaking cannot see the picture." scene_description must describe a busy, everyday scene with 5-8 people doing distinct, describable activities, plus objects, signs and setting details.
Task 4 Making Predictions: "In this picture, what do you think will most probably happen next?" scene_description must show a scene where several things are clearly about to happen.
Task 5 Comparing and Persuading: the test-taker's family is choosing between two options (e.g. two cars, two vacation packages, two apartments). options = exactly 2 OptionCards with 3-4 concrete facts each (price, size, location, features). third_option = the option a family member prefers, with 3-4 facts. instructions: "Your family is choosing ... Choose the option you prefer. In the next section, you will need to persuade a family member that your choice is better." (the app shows the persuasion step afterwards: "Persuade <family member> that your choice is better than the option they prefer. Explain the reasons.")
Task 6 Dealing with a Difficult Situation: a situation with a dilemma involving two people; options = exactly 2 OptionCards, each "Talk to <person> about ..." with details as a single-item list; instructions ask the test-taker to choose ONE and speak to that person, explaining.
Task 7 Expressing Opinions: a debatable everyday or social question (e.g. "Should cities ban cars downtown?"). Ask them to state and support their opinion.
Task 8 Describing an Unusual Situation: an unusual object or situation (e.g. an odd-shaped chair in a store); the test-taker phones someone to describe it and make a recommendation or ask a question. scene_description must describe the object in vivid visual detail (shape, colour, size, parts).

requirements: 2-4 short items describing what a complete answer must do for this specific prompt.
For tasks without images, scene_description = "". For tasks other than 5 and 6, options = [] and third_option = null.
"""

SVG_SYSTEM = """You are an illustrator who draws clear, friendly flat-style scenes as SVG for an English speaking test.
Output ONLY a complete SVG document, nothing before or after it. Requirements:
- <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 500"> with a full background.
- Draw every person, object and action listed in the description so a test-taker can talk about each one; make actions
  recognizable (poses, props), give people varied clothing colours, add setting details (sky, buildings, furniture, signs).
- Simple shapes (rect, circle, ellipse, path, polygon, line, text). You may use <g> and <defs> gradients.
- No <script>, no event handlers, no <foreignObject>, no external images, links or fonts. Text only for short signs.
- Keep it under about 400 elements."""


def reading_system(kind: str) -> str:
    part = READING_PARTS[kind]
    n = part["questions"]
    layouts = {
        "r1": f"""Part 1 layout ({n} questions):
- passages[0] (id p1): a personal letter or email from one person to another (300-360 words), with names and specific details.
- questions q1-q6: multiple choice (4 options) about p1; passage_id "p1"; blank=false.
- passages[1] (id p2): the reply (140-180 words), which refers back to details in p1. It contains exactly 5 inline blank markers [[q7]] [[q8]] [[q9]] [[q10]] [[q11]], each replacing a short phrase.
- questions q7-q11: blank=true, prompt "Blank 7" etc., passage_id "p2", 4 short options each; the correct option is the only one consistent with BOTH p1 and the grammar of the sentence. evidence_quote comes from p1.""",
        "r2": f"""Part 2 layout ({n} questions):
- passages[0] (id p1): a diagram passage: label it with what it is (e.g. "Community Centre Program Schedule"); text = one sentence of context; diagram = a table with 4-6 columns and 4-6 rows of concrete data (times, prices, places, features), plus 1-3 notes.
- passages[1] (id p2): an email (180-230 words) in which the writer discusses choices from the diagram; it contains exactly 5 inline blank markers [[q1]] ... [[q5]] each replacing a short phrase or value.
- questions q1-q5: blank=true, passage_id "p2", 4 options; the correct option requires combining information in the email with the diagram. evidence_quote is copied verbatim from a diagram cell or the email.
- questions q6-q8: multiple choice (4 options) about the email, passage_id "p2", blank=false.""",
        "r3": f"""Part 3 layout ({n} questions):
- passages p1-p4, labelled "Paragraph A" to "Paragraph D": one informational article (each paragraph 90-130 words) on a single topic, each paragraph with a distinct focus.
- questions q1-q9: each prompt is a statement that paraphrases information from exactly one paragraph, or that is not in any paragraph. options exactly ["A", "B", "C", "D", "E: Not given in any of the paragraphs"]. passage_id = the paragraph id, or "" for E. Use E for 1 or 2 questions. Statements must paraphrase (not copy) the text. evidence_quote = verbatim words from the matching paragraph ("" for E).""",
        "r4": f"""Part 4 layout ({n} questions):
- passages[0] (id p1): a news or magazine article (380-450 words) about an issue, presenting at least two clearly attributed viewpoints.
- questions q1-q5: multiple choice (4 options) about viewpoints, purpose, inference and details in p1; passage_id "p1"; blank=false.
- passages[1] (id p2): a reader's comment responding to the article (130-170 words) with exactly 5 inline blanks [[q6]] ... [[q10]].
- questions q6-q10: blank=true, passage_id "p2", 4 options; the correct option is the only one consistent with the article. evidence_quote from p1.""",
    }
    return COMMON + f"""

# Reading: {part['name']}
{layouts[kind]}

Rules for every question:
- Exactly one option is correct; distractors are plausible (mention words from the text, or are partly true) but clearly wrong on careful reading.
- Test understanding (paraphrase, inference, purpose, attitude), not word-matching: the correct option must not copy a long phrase from the text.
- answer_index is 0-based. Spread correct answers across positions.
- evidence_quote must be copied character-for-character from the passage (or diagram cell) - it is checked by software.
- explanation: 1-2 sentences on why the answer is right and the most tempting distractor is wrong.
- Inline blanks: the [[id]] marker appears exactly once, in the passage text, where the missing phrase goes.
- diagram is null for every passage except Reading Part 2's diagram passage."""


def listening_system(kind: str) -> str:
    part = LISTENING_PARTS[kind]
    n = part["questions"]
    layouts = {
        "l1": "3 segments (seg1, seg2, seg3) of one conversation between two people (A, B) who are solving a problem; each segment 150-220 words. Questions: 3 about seg1, 3 about seg2, 2 about seg3 (q1-q8).",
        "l2": "1 segment (seg1): an everyday conversation between two people (A, B), 280-340 words. Questions q1-q5.",
        "l3": "1 segment (seg1): a conversation (A, B) in which one person explains information to the other (e.g. a program, a procedure, a trip), 320-380 words. Questions q1-q6.",
        "l4": "1 segment (seg1): a local news report read by one narrator (N), 260-320 words, with names, numbers and a quote from someone involved. Questions q1-q5.",
        "l5": "1 segment (seg1): a discussion among three people (A, B, C), e.g. colleagues planning something or a family deciding, 420-500 words. scene_description = what a video would show (setting, people). Questions q1-q8.",
        "l6": "1 segment (seg1): a radio-style talk by one or two speakers presenting two or more viewpoints on an issue, 360-420 words. Questions q1-q6 focus on viewpoints, reasons, attitudes and inference.",
    }
    return COMMON + f"""

# Listening: {part['name']} ({n} questions)
{layouts[kind]}

The script will be read aloud by text-to-speech, so:
- Write natural spoken English: contractions, short turns, discourse markers ("Well,", "Actually,", "Oh, right."), occasional rephrasing. No stage directions, no sound effects, no speaker names inside the line text.
- Each speaker has a gender (two-person conversations: one female, one male) and a realistic name and role.
- context = what the test-taker is told before listening (e.g. "You will hear a conversation between a tenant and her building manager.").

Rules for every question:
- {n} questions total, ids q1..q{n}; passage_id = the segment the answer comes from.
- 4 options, exactly one correct; distractors plausible (mention things said in the audio) but clearly wrong for a careful listener.
- Mix question types: specific details, main idea, speaker's purpose or feeling, inference, what will happen next.
- The correct option paraphrases the audio rather than copying it.
- answer_index is 0-based; spread correct answers across positions.
- evidence_quote must be copied character-for-character from one line of the script - it is checked by software.
- blank=false for all listening questions. scene_description = "" except for Part 5."""


SOLVER_SYSTEM = """You are a careful test-taker. Answer every multiple-choice question using ONLY the material provided.
Return the 0-based index of the best option for every question id, and confident=false if two options seem equally
defensible or none is clearly supported."""

REPAIR_SYSTEM_SUFFIX = """

You are now fixing a practice set that failed automatic quality checks. Return the COMPLETE corrected set in the same
format. Rewrite only what is needed to fix the listed problems (usually the question, its options, its answer key or its
evidence_quote; sometimes one sentence of the text so the answer becomes unambiguous). Keep everything else identical."""

DRILL_SYSTEM = """You are a CELPIP writing and speaking coach. The learner is fixing one of their past mistakes. Judge whether
their new sentence fixes the original error, is grammatical and natural, and keeps the meaning. Be strict but encouraging.
better_version = the most natural correct version (may equal theirs)."""
