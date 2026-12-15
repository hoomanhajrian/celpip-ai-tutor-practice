"""Speaking Tasks 1-4: illustrative samples at levels 5, 7, 9 and 11, plus templates.

Samples are transcripts of what a test-taker might say. They are written for this app, not official
CELPIP samples, and their levels are careful estimates using app/rubrics/speaking.md. A transcript
can't show pronunciation or intonation, which also affect Listenability; hesitations ("um", "uh")
and repetitions are written in to show fluency. Scores: content_coherence, vocabulary, listenability,
task_fulfillment.
"""


def sample(level, cc, voc, lis, tf, text, why, nxt):
    return {"target": level, "scores": {"content_coherence": cc, "vocabulary": voc, "listenability": lis,
                                        "task_fulfillment": tf}, "text": " ".join(text.split()), "why": why, "next": nxt}


MARKET_SCENE = (
    "A farmers' market in a city park on a sunny morning. In the centre, a vendor in a green apron stands behind a "
    "vegetable stall under a green awning, and a woman pushing a baby stroller is paying him. On the right, two children "
    "sit on a bench eating ice cream cones; behind them a man plays guitar with his case open, and a few people have "
    "stopped to listen. On the left, a small dog off its leash has its front paws on a table and is knocking over a "
    "basket of apples. A sign says \"Fresh Strawberries $5\". In the background, an elderly couple sits at a picnic table "
    "under a large tree."
)

S1 = {
    "prompt": {
        "title": "Advice about a job offer in another city",
        "text": ("Your friend Maria has been offered a job in Calgary. The salary is much higher than at her current job in "
                 "Toronto, but she would have to move away from her family and friends. She isn't sure what to do. "
                 "Give Maria some advice about whether she should accept the job."),
    },
    "samples": [
        sample(5, 5, 5, 5, 5, """
Hi Maria. Um, I think you should, uh, take the job. Because the money is more, it's good for you. Um... Calgary is,
uh, nice city, I think. But, uh, family is important also. Um, you can, you can visit your family, uh, sometime. In
holiday. And you can call them, video call, every day. Um... so I think the job is good. Uh, you can try. If you don't
like, you come back. Okay. Good luck.
""", [
            "One main piece of advice with very little development; the ideas are a short list rather than connected reasons.",
            "Frequent hesitations and long pauses; only about 60 seconds of the 90 are used.",
            "Very simple vocabulary and frequent small errors (\"nice city\", \"in holiday\", \"if you don't like\").",
        ], "Prepare two pieces of advice with one reason and one example each, and keep talking for the full 90 seconds."),
        sample(7, 7, 7, 7, 8, """
Hi Maria, I heard about your job offer in Calgary. Congratulations! I think you should accept it, but you need to
think about a few things first. First, the salary is much higher, so you can save more money and maybe buy a house in
the future. Calgary is also a growing city, and there are a lot of opportunities there for your career. Second, about
your family, I know it's hard to move away from them. But, um, Calgary is not so far. It's only, like, a four-hour
flight, so you can visit them on holidays. You can also call them every day. And maybe you can make new friends at
your new job. So, in my opinion, this is a good chance for you and you should take it. If it doesn't work out, you can
always come back to Toronto.
""", [
            "Clear advice with two supported points (money and family) and a sensible ending.",
            "Mostly fluent with a few fillers (\"um\", \"like\"); easy to follow.",
            "Vocabulary is adequate but general (a lot of opportunities, a good chance); structures are mostly simple.",
        ], "Give more specific, vivid support (what the money would let her do), show more empathy for her worry, and use conditionals (\"If I were you…\")."),
        sample(9, 9, 9, 9, 10, """
Hi Maria, first of all, congratulations on the offer. That's a big achievement. I know this is a tough decision, so
let me share a few thoughts. Honestly, I think you should seriously consider taking it. A much higher salary would make
a real difference: you could pay off your student loan faster and maybe even save for a down payment, which is almost
impossible in Toronto right now. Also, Calgary has a strong job market, so this move could open doors for your career
down the road. Now, I completely understand that leaving your family is the hardest part. But you wouldn't be cutting
ties with them. Flights between Calgary and Toronto are frequent, and with a better salary you could afford to come
home for holidays and birthdays. My advice would be to ask the company if you can start with a one-year commitment.
That way, if you really miss home, you'll have a clear chance to reconsider. Whatever you decide, I'm sure you'll make
the right choice.
""", [
            "Well-organized advice: each point has a reason and a concrete consequence, and her main worry is addressed directly.",
            "Natural, idiomatic vocabulary (open doors, down the road, cutting ties, a down payment).",
            "A practical extra suggestion (a one-year commitment) shows mature thinking; the full 90 seconds are used fluently.",
        ], "For 10+, use even more precise and natural phrasing, and vary sentence rhythm and emphasis."),
        sample(11, 11, 11, 11, 11, """
Maria, before anything else, congratulations. Being headhunted by a Calgary firm says a lot about how well you've been
doing. I know you're torn, so here's my honest take: I'd lean towards accepting, but on your own terms. Financially,
it's a no-brainer. With that salary bump, and no provincial sales tax in Alberta, you'd be able to put real money
aside, something that's next to impossible with Toronto rents. Career-wise, it's also a chance to take on more
responsibility early, which tends to pay off for years. That said, I don't want to brush aside the family side of
things, because I know how close you are to your parents. The way I see it, the distance is manageable if you plan for
it. Book your flights home for Thanksgiving and Christmas the moment you sign, and set up a standing Sunday call. What
I'd really suggest, though, is negotiating before you say yes: ask for a relocation package, or even a few remote weeks
a year. And if, after a year, it isn't for you, Toronto will still be here.
""", [
            "Sophisticated, nuanced advice (\"accepting, but on your own terms\") with a clear, persuasive structure.",
            "Rich, precise, idiomatic vocabulary (headhunted, a no-brainer, brush aside, a standing Sunday call).",
            "Effortless cohesion (That said, The way I see it, What I'd really suggest, though) and a memorable close.",
        ], "Level 12 sounds completely effortless, with no hesitation at all and perfect control of emphasis and tone."),
    ],
    "template": {
        "structure": [
            "0–10 s: greet the person by name, show empathy, and give your overall advice.",
            "10–40 s: advice 1, with a reason and a concrete example or consequence.",
            "40–70 s: advice 2, usually answering their worry, with a practical step.",
            "70–85 s: a third tip or a compromise.",
            "85–90 s: wrap up with encouragement. Keep talking until about 5 seconds before the end.",
        ],
        "skeleton": """Hi [name], [congratulations / I'm sorry to hear about ___]. I know this is a [tough] decision, so here's what I think. If I were you, I'd [main advice].

First of all, [reason]. For example, [concrete detail]. That means [benefit].

I know you're worried about [their concern]. But [why it's manageable], and you could [practical step].

Another thing you could do is [extra tip or compromise], so that [benefit].

Whatever you decide, [encouraging close].""",
        "ladder": [
            {"move": "Opening",
             "7": "Hi Maria, I heard about your job offer. Congratulations!",
             "9": "Hi Maria, first of all, congratulations. I know this is a tough decision, so let me share a few thoughts.",
             "11": "Maria, before anything else, congratulations. I know you're torn, so here's my honest take."},
            {"move": "Giving advice",
             "7": "I think you should accept the job.",
             "9": "Honestly, I think you should seriously consider taking it.",
             "11": "I'd lean towards accepting, but on your own terms."},
            {"move": "Giving a reason",
             "7": "The salary is higher, so you can save more money.",
             "9": "A much higher salary would make a real difference: you could pay off your student loan faster.",
             "11": "Financially, it's a no-brainer. You'd be able to put real money aside."},
            {"move": "Answering their worry",
             "7": "I know it's hard to move away from your family.",
             "9": "I completely understand that leaving your family is the hardest part, but you wouldn't be cutting ties with them.",
             "11": "I don't want to brush aside the family side of things. The way I see it, the distance is manageable if you plan for it."},
            {"move": "Closing",
             "7": "So I think it's a good chance for you.",
             "9": "Whatever you decide, I'm sure you'll make the right choice.",
             "11": "And if, after a year, it isn't for you, Toronto will still be here."},
        ],
        "tips": [
            "Use the 30 seconds of preparation to choose 2 pieces of advice and one example for each. Write key words, not sentences.",
            "Talk to the person (you, your) the whole time: it's a conversation, not a speech.",
            "Use advice language: If I were you, I'd…; You might want to…; It might be worth…",
            "Speak for close to the full 90 seconds. Stopping at 50 seconds limits Task Fulfillment.",
        ],
    },
}

S2 = {
    "prompt": {
        "title": "A time you helped someone",
        "text": "Talk about a time when you helped someone who was in a difficult situation. What happened, and how did you feel afterwards?",
    },
    "samples": [
        sample(5, 5, 4, 5, 5, """
Um, one time, uh, I help my neighbour. She is old lady. Uh, her car is, um, not start. In winter. Very cold. So I, uh,
I help her. I call, uh, my friend, he have car and, uh, we, we fix. Um... after, she is very happy. She give me
cookies. Uh, I feel good. Yes. Um. That's it.
""", [
            "The basic story is understandable, but it is a list of short facts with very little detail.",
            "Present tense is used for past events throughout (\"I help\", \"she give\"), with frequent hesitations.",
            "Very limited vocabulary; the speaker stops well before the 60 seconds are up.",
        ], "Tell the story in the past tense with 2–3 details (when, where, what exactly happened), and finish with how you felt and why."),
        sample(7, 7, 7, 7, 8, """
I want to talk about a time when I helped my neighbour last winter. It was a very cold morning, about minus twenty-five,
and she couldn't start her car. She had a doctor's appointment, so she was really worried. I saw her from my window, so
I went outside to help. I had booster cables in my car, so we connected the two cars and after a few minutes, her car
started. She was so happy, and she thanked me many times. Later, she brought me some homemade cookies. I felt really
good after that, because, um, it was a small thing for me but it was very important for her.
""", [
            "A complete story in the right order, with relevant details (minus twenty-five, the doctor's appointment, booster cables).",
            "Past tenses are mostly correct and the speech is fluent with few fillers.",
            "Vocabulary is adequate; sentences are often joined with \"so\" and \"and\".",
        ], "Use more varied past forms (past continuous, past perfect), more vivid words, and a reflection that goes beyond \"I felt good\"."),
        sample(9, 9, 9, 9, 9, """
A situation that comes to mind happened last January, during that brutal cold snap when temperatures dropped to around
minus thirty. I was getting ready for work when I noticed my elderly neighbour, Mrs. Chen, standing beside her car
looking really stressed. It turned out her battery had died, and she had a specialist appointment she'd been waiting
months for. Luckily, I had booster cables in my trunk, so I pulled my car up next to hers and walked her through it.
Within ten minutes, her engine was running and she made it to the clinic on time. She showed up at my door the next day
with a tray of homemade dumplings. Honestly, it made me realize how much a small gesture can mean to someone, and it
actually brought us a lot closer as neighbours.
""", [
            "Vivid, well-sequenced story with a clear beginning, problem, action and outcome.",
            "Varied past tenses used accurately (was getting ready, had died, she'd been waiting).",
            "Natural vocabulary (a brutal cold snap, walked her through it, a small gesture) and a thoughtful reflection.",
        ], "For 10+, make the language even more precise and expressive, and deepen the reflection."),
        sample(11, 11, 11, 11, 11, """
The first thing that springs to mind is a bitterly cold morning last January, one of those minus-thirty days when you
can feel the air sting your face. As I was scraping my windshield, I spotted my neighbour, Mrs. Chen, who's in her
eighties, staring helplessly at her car. Her battery had given out, and she was due at a cardiology appointment she'd
waited nearly four months for. I keep booster cables in my trunk, so I got her engine going within a few minutes and,
since she was visibly shaken, offered to drive her there myself. What stayed with me, though, wasn't her thank-you. It
was realizing how isolated some seniors are in winter. Since then, I've made a point of checking in on her whenever
there's a storm.
""", [
            "Engaging storytelling with sensory detail (the air sting your face) and a well-chosen focus.",
            "Precise, sophisticated vocabulary (bitterly cold, visibly shaken, made a point of) used naturally.",
            "The reflection is insightful and connects to a lasting change in behaviour.",
        ], "Level 12 combines this with completely effortless delivery and expressive intonation."),
    ],
    "template": {
        "structure": [
            "0–8 s: set the scene: when, where and who.",
            "8–35 s: what happened, in order, with 2–3 vivid details (use past tenses).",
            "35–50 s: what you did and how it ended.",
            "50–60 s: how you felt and what you learned.",
        ],
        "skeleton": """A [time / situation] that comes to mind happened [when], when I was [where / doing what].

[What happened first]. Then [the problem or turning point], so I [action].

In the end, [result]. [A small detail that makes it real.]

It made me feel [emotion], and it taught me [lesson].""",
        "ladder": [
            {"move": "Setting the scene",
             "7": "I want to talk about a time when I helped my neighbour last winter.",
             "9": "A situation that comes to mind happened last January, during that brutal cold snap.",
             "11": "The first thing that springs to mind is a bitterly cold morning last January."},
            {"move": "Telling what happened",
             "7": "She couldn't start her car, so I went outside to help.",
             "9": "It turned out her battery had died, and she had a specialist appointment she'd been waiting months for.",
             "11": "Her battery had given out, and she was due at an appointment she'd waited nearly four months for."},
            {"move": "The outcome",
             "7": "After a few minutes, her car started.",
             "9": "Within ten minutes, her engine was running and she made it to the clinic on time.",
             "11": "I got her engine going within minutes and, since she was visibly shaken, offered to drive her there myself."},
            {"move": "Feelings and lesson",
             "7": "I felt really good after that.",
             "9": "It made me realize how much a small gesture can mean to someone.",
             "11": "What stayed with me wasn't her thank-you. It was realizing how isolated some seniors are in winter."},
        ],
        "tips": [
            "Pick a simple story you can tell fluently. A modest story told well beats an exciting one full of pauses.",
            "Mix past simple, past continuous and past perfect (\"I was scraping my windshield when I noticed…\").",
            "Answer every part of the question, for example what happened and how you felt.",
        ],
    },
}

S3 = {
    "prompt": {
        "title": "A farmers' market",
        "text": ("Describe some things that are happening in the picture below as well as you can. "
                 "The person with whom you are speaking cannot see the picture."),
        "scene": MARKET_SCENE,
    },
    "samples": [
        sample(5, 5, 4, 5, 5, """
Um, in the picture is, uh, a market. Outside. There are, um, many people. One man is sell vegetable. A woman, she have
a baby, um, baby car. Two children eat ice cream. Uh, there is a dog. The dog is, uh, on the table. Um, there is a man
with guitar. And, uh, old people sit. Uh, it is sunny day.
""", [
            "Mentions several things in the picture but gives no locations, so the listener can't picture the scene.",
            "Errors in basic forms (\"is sell\", \"she have\") and gaps in vocabulary (\"baby car\" for stroller).",
            "Many pauses; the description stops early.",
        ], "Start with an overview, then move around the picture (in the middle, on the left…) using the present continuous."),
        sample(7, 7, 7, 7, 8, """
This picture shows a farmers' market in a park. It's a sunny day and there are a lot of people. In the middle, there
is a man selling vegetables at a stall with a green roof. A woman with a baby stroller is paying him. On the right
side, two kids are sitting on a bench and eating ice cream. Behind them, a man is playing the guitar and some people
are listening to him. On the left, there is a small dog. It is standing on a table and it's pushing a basket of apples,
so some apples are falling down. There is also a sign that says fresh strawberries, five dollars. In the back, an old
couple is sitting at a picnic table under a big tree.
""", [
            "Organized description that covers the whole picture with clear locations.",
            "Accurate present continuous, though \"there is\" is repeated often.",
            "Adequate but plain vocabulary (a green roof, a big tree, falling down).",
        ], "Add one precise detail for each person, vary the sentence starts, and use more exact words (awning, busker, toppling)."),
        sample(9, 9, 9, 9, 10, """
Okay, so this picture shows a busy farmers' market in a city park on what looks like a sunny Saturday morning. Right
in the middle, there's a vendor in a green apron standing behind a stall that's packed with fresh vegetables, under a
bright green awning. A young mother pushing a stroller is handing him some money. Over on the right, two kids are
sitting on a bench, happily eating ice cream cones. Just behind them, a street musician is playing the guitar with his
case open for tips, and a small group has stopped to listen. Meanwhile, on the left, there's a bit of chaos: a little
dog without a leash has jumped up with its front paws on a table, and it's knocking a basket of apples onto the
ground. There's also a sign advertising fresh strawberries for five dollars. And in the background, an elderly couple
is relaxing at a picnic table in the shade of a huge tree.
""", [
            "Systematic and vivid: an overview, then each area with a clear location and a telling detail.",
            "Good range of precise vocabulary (vendor, awning, case open for tips, a bit of chaos).",
            "Varied sentence structures and smooth transitions (Just behind them, Meanwhile).",
        ], "For 10+, use even more exact verbs and descriptive phrases, and keep the delivery effortless."),
        sample(11, 11, 11, 11, 11, """
This is a lively farmers' market set up in a park, and judging by the shadows, it's late morning on a bright, sunny day.
The focal point is a produce stall right in the centre, shaded by a green awning and overflowing with vegetables. The
vendor, who's wearing a matching green apron, is taking payment from a young woman with a stroller. To the right, a
couple of kids are perched on a bench, completely absorbed in their ice cream cones, while just behind them a busker is
strumming a guitar, his case propped open for donations, drawing a small crowd. The funniest detail, though, is on the
far left: a scruffy little dog has slipped its leash and planted its front paws on a display table, sending a basket of
apples tumbling to the ground. A sign nearby advertises strawberries at five dollars a box, and off in the background,
an elderly couple is enjoying the shade at a picnic table beneath a sprawling maple.
""", [
            "Paints a precise mental picture, with priorities (the focal point, the funniest detail) guiding the listener.",
            "Sophisticated, exact vocabulary (perched, absorbed in, busker, strumming, slipped its leash, tumbling, sprawling).",
            "Complex, varied structures (participle clauses, \"judging by the shadows\") used naturally.",
        ], "Level 12 adds completely natural, effortless delivery at this level of precision."),
    ],
    "template": {
        "structure": [
            "0–8 s: overview: where it is, the time or weather, the general activity.",
            "8–45 s: move around the picture (centre → right → left → background). For each area: who, what they're doing, one detail.",
            "45–55 s: small details: signs, colours, objects.",
            "55–60 s: wrap up with the overall mood.",
        ],
        "skeleton": """This picture shows [place] on [time / weather]. It looks [busy / peaceful].

Right in the middle, there's [person] who is [verb-ing] [detail].

To the right, [people] are [verb-ing], while just behind them, [person] is [verb-ing].

Over on the left, [person / animal] is [verb-ing], and [result].

I can also see [sign / object], and in the background, [people] are [verb-ing].

Overall, it looks like [mood].""",
        "ladder": [
            {"move": "Overview",
             "7": "This picture shows a farmers' market in a park.",
             "9": "This picture shows a busy farmers' market in a city park on what looks like a sunny Saturday morning.",
             "11": "This is a lively farmers' market set up in a park, and judging by the shadows, it's late morning."},
            {"move": "Locating people",
             "7": "On the right side, there are two kids.",
             "9": "Over on the right, two kids are sitting on a bench.",
             "11": "To the right, a couple of kids are perched on a bench."},
            {"move": "Describing an action",
             "7": "A man is playing the guitar.",
             "9": "A street musician is playing the guitar with his case open for tips.",
             "11": "A busker is strumming a guitar, his case propped open for donations, drawing a small crowd."},
            {"move": "Adding a detail",
             "7": "The dog is on the table and some apples are falling.",
             "9": "A little dog has jumped up with its front paws on a table, knocking a basket of apples onto the ground.",
             "11": "A scruffy little dog has slipped its leash and planted its front paws on a display table, sending a basket of apples tumbling."},
        ],
        "tips": [
            "Your listener can't see the picture: give locations (in the foreground, to the left of, just behind).",
            "Use the present continuous for actions, and \"there is / there are\" for objects, but don't start every sentence with \"there is\".",
            "Describe 5–6 people or things in detail rather than listing 12 quickly.",
        ],
    },
}

S4 = {
    "prompt": {
        "title": "What will happen next at the market?",
        "text": "In this picture, what do you think will most probably happen next?",
        "scene": MARKET_SCENE,
    },
    "samples": [
        sample(5, 5, 4, 5, 5, """
Um, I think the dog, uh, eat the apple. And the man, uh, he will angry. Um, the children, they, uh, finish ice cream.
And, uh, maybe the woman go home with baby. Um, the guitar man get money. Yes.
""", [
            "A few simple predictions, but with no reasons and very little detail.",
            "Future forms are missing or wrong (\"the dog eat\", \"he will angry\").",
            "Short answer with frequent pauses; most of the time is unused.",
        ], "Use will / going to / probably for each prediction, link it to something in the picture, and speak for the full minute."),
        sample(7, 7, 7, 7, 8, """
I think a few things will happen next. First, the apples will fall on the ground and roll everywhere, and the vendor
will be upset. The dog's owner will probably come and catch the dog and say sorry to the vendor. Maybe the owner will
pay for the apples. Next, the woman with the stroller will take her vegetables and continue shopping. The two kids will
finish their ice cream, and their parents will probably take them to listen to the music. I also think some people will
give money to the guitar player because he is playing well.
""", [
            "Several logical predictions about different people, mostly with reasons.",
            "Future forms are correct but repetitive (will, will probably, maybe… will).",
            "Clear and fluent, with plain vocabulary.",
        ], "Vary the ways you predict (is about to, I'd expect, I wouldn't be surprised if) and add more vivid detail."),
        sample(9, 9, 9, 9, 9, """
I think the next few moments are going to be pretty eventful. Most likely, that basket is going to tip over completely,
and apples will go rolling across the grass. The vendor at the next table will probably rush over to rescue what he
can, and he might not be too happy about it. At that point, I'd expect the dog's owner to come running, grab the leash,
and apologize, and to be fair, they'll probably offer to pay for the damaged apples. Meanwhile, the kids on the bench
seem to be watching the whole thing, so they might jump up to help collect the apples, or maybe even try to pet the
dog. As for the musician, the commotion will probably draw even more people his way, so I wouldn't be surprised if he
ends up with a few more tips in his guitar case.
""", [
            "Predictions are logical, connected to clues in the picture, and cover several people.",
            "A good range of ways to talk about the future (is going to, I'd expect, might, I wouldn't be surprised if).",
            "Natural vocabulary (eventful, rescue what he can, the commotion).",
        ], "For 10+, add more precise, expressive language and a little humour or personality."),
        sample(11, 11, 11, 11, 11, """
Well, it looks like that little dog is about to cause a scene. Any second now, that basket is going to go over, and
there'll be apples rolling in every direction, probably right under people's feet. I'd imagine the vendor will dash out
from behind his stall, half laughing and half exasperated, and start scooping them up. The owner, who's presumably
somewhere nearby, will come racing over, mortified, clip the leash back on and insist on paying for the bruised fruit. I
suspect the two kids on the bench will abandon their ice cream to chase down stray apples, or, more likely, to make a
fuss over the dog. And ironically, the musician might come out ahead: a bit of commotion tends to draw a crowd, so he
could well pick up a few extra loonies and toonies. All in all, I think it'll be a moment of chaos that ends with
everyone smiling.
""", [
            "Vivid, coherent predictions that build into a little story, with a clear overall conclusion.",
            "Sophisticated vocabulary and idiom (cause a scene, exasperated, mortified, come out ahead).",
            "A wide variety of future and hedging forms (any second now, I'd imagine, presumably, could well).",
        ], "Level 12 sounds completely effortless and natural at this level of precision."),
    ],
    "template": {
        "structure": [
            "0–5 s: frame it: several things are about to happen.",
            "5–50 s: 3–4 predictions, each linked to a clue in the picture (\"because…\", \"judging by…\").",
            "50–60 s: the most likely overall outcome.",
        ],
        "skeleton": """Looking at this picture, I think a few things are about to happen.

Most likely, [prediction 1], because [clue in the picture]. When that happens, [person] will probably [reaction].

I'd also expect [prediction 2], since [clue].

Meanwhile, [prediction 3]. I wouldn't be surprised if [extra detail].

All in all, I think [overall outcome].""",
        "ladder": [
            {"move": "Making a prediction",
             "7": "The apples will fall on the ground.",
             "9": "Most likely, that basket is going to tip over completely.",
             "11": "Any second now, that basket is going to go over."},
            {"move": "Describing a reaction",
             "7": "The vendor will be upset.",
             "9": "The vendor will probably rush over to rescue what he can.",
             "11": "I'd imagine the vendor will dash out from behind his stall, half laughing and half exasperated."},
            {"move": "Hedging",
             "7": "Maybe the owner will pay for the apples.",
             "9": "To be fair, they'll probably offer to pay for the damaged apples.",
             "11": "The owner, who's presumably somewhere nearby, will insist on paying for the bruised fruit."},
            {"move": "Wrapping up",
             "7": "I think everyone will be happy in the end.",
             "9": "I wouldn't be surprised if he ends up with a few more tips.",
             "11": "All in all, I think it'll be a moment of chaos that ends with everyone smiling."},
        ],
        "tips": [
            "Talk about the future, not the present: will, be going to, be about to, probably, likely, might, could.",
            "Link each prediction to something you can see, so it sounds logical.",
            "Cover different people in the picture, not just one event.",
        ],
    },
}

SPEAKING_GUIDE_1 = {"s1": S1, "s2": S2, "s3": S3, "s4": S4}
