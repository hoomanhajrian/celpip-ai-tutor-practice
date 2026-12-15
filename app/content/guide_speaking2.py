"""Speaking Tasks 5-8: illustrative samples at levels 5, 7, 9 and 11, plus templates.
Same conventions as guide_speaking.py (not official samples; levels are estimates)."""

from .guide_speaking import sample

S5 = {
    "prompt": {
        "title": "A family vacation: Banff camping vs. an Alaska cruise",
        "text": ("Your family is planning a one-week summer vacation. You chose the camping trip. Your brother prefers "
                 "the cruise. Persuade your brother that your choice is better than the option he prefers. Explain the reasons."),
        "options": [
            {"name": "Your choice: Camping in Banff National Park",
             "detail": "7 nights · $1,600 including campsite, gear rental and car rental · hiking, canoeing, wildlife"},
            {"name": "Your brother's choice: Alaska cruise",
             "detail": "7 nights · $5,500 · all meals included · whale watching · departs from Vancouver"},
        ],
    },
    "samples": [
        sample(5, 5, 4, 5, 5, """
Um, I like the camping in Banff. Uh, it's cheap. Only, uh, sixteen hundred. Cruise is, uh, very expensive. Five
thousand. Um, and in Banff we can, uh, hiking and see animal. On the ship, uh, maybe boring. Um, so camping is better.
Please, uh, choose camping.
""", [
            "The choice and two basic reasons (price, activities) are there, but nothing is developed or really compared.",
            "Errors in basic forms (\"we can hiking\", \"see animal\") and the price is misquoted.",
            "Short, with frequent pauses; it doesn't really address the brother's preference.",
        ], "Compare the two options directly using the numbers on the cards, and say why your choice also gives your brother what he wants."),
        sample(7, 7, 7, 7, 8, """
I know you like the Alaska cruise, but I think camping in Banff is a better choice for our family. First, it is much
cheaper. The cruise costs five thousand five hundred dollars, but the camping trip is only sixteen hundred, so we can
save almost four thousand dollars. We can use that money for something else, like the kids' activities. Second, in
Banff we can do a lot of activities, like hiking, canoeing and seeing wild animals. On a cruise, we have to stay on the
ship most of the time. Also, we can drive to Banff, so it's easier. I think the kids will have more fun in nature. So
please think about it.
""", [
            "Clear persuasion with two compared reasons (cost, activities), using facts from the cards.",
            "Fluent and easy to follow; comparisons are simple (cheaper, but, more fun).",
            "Vocabulary is adequate; the brother's reason for wanting the cruise isn't addressed.",
        ], "Acknowledge what your brother likes about the cruise, then show how your option beats it on that point too."),
        sample(9, 9, 9, 9, 10, """
I can see why the Alaska cruise appeals to you. Whale watching would be amazing. But hear me out, because I really
think Banff makes more sense for us. The biggest factor is cost: the cruise is fifty-five hundred dollars, while the
camping trip is sixteen hundred, and that already includes gear and a rental car. That's almost four thousand dollars we
could put toward the kids' hockey fees. Beyond the money, Banff gives us far more freedom. On a cruise, we'd be tied to
the ship's schedule, whereas in Banff we can hike, canoe on Lake Louise and see elk and bighorn sheep on our own
timetable. And since you mentioned wildlife, I'd argue we're actually more likely to see animals up close in the Rockies
than from a ship's deck. So, what do you say? Shall we go camping?
""", [
            "Persuasive structure: fair acknowledgement, two strong comparisons, then the brother's own reason turned into support.",
            "Precise comparative language (while, whereas, far more, more likely… than).",
            "Natural vocabulary (hear me out, tied to the schedule, on our own timetable) and an inviting close.",
        ], "For 10+, make the persuasion even more vivid and natural, with richer and more precise phrasing."),
        sample(11, 11, 11, 11, 11, """
Look, I get the appeal of the cruise. Someone else does the cooking, and whales are hard to beat. But let me make the
case for Banff, because I think it's the smarter choice on just about every front. Start with the price tag:
fifty-five hundred dollars versus sixteen hundred, and the camping package even throws in the gear and a rental car.
We'd be pocketing close to four thousand dollars, which more than covers the kids' summer camps. Then there's the kind
of trip we'd actually have. On a cruise, we're at the mercy of the ship's itinerary, queuing for buffets with three
thousand strangers. In Banff, we set our own pace: a sunrise hike, an afternoon paddling on Moraine Lake, marshmallows
by the fire. And if wildlife is the draw, the Rockies deliver. Honestly, it's the trip the kids will still be talking
about in ten years.
""", [
            "Highly persuasive and well organized (Start with…, Then there's…, And if…), with a memorable final line.",
            "Sophisticated, idiomatic language (on just about every front, throws in, at the mercy of, the Rockies deliver).",
            "Vivid contrasts make the comparison concrete and appealing.",
        ], "Level 12 combines this with completely effortless, expressive delivery."),
    ],
    "template": {
        "structure": [
            "Choose step (60 s): pick the option with the clearest advantages, not necessarily your favourite.",
            "0–8 s: acknowledge the family member's choice fairly, then state yours.",
            "8–30 s: comparison 1 (usually cost or practicality), using numbers from the cards.",
            "30–50 s: comparison 2 (experience or benefits). Turn their reason into support for your option if you can.",
            "50–60 s: closing appeal or question.",
        ],
        "skeleton": """I can see why [their option] appeals to you: [its strength]. But hear me out, because I think [your option] is the better choice.

The biggest difference is [factor]: [their option] [fact], while [your option] [fact]. That means [benefit].

On top of that, [your option] [advantage], whereas [their option] [disadvantage].

And since you care about [their priority], [your option] actually [how it gives them that].

So, what do you say? Shall we [go with your option]?""",
        "ladder": [
            {"move": "Acknowledging their choice",
             "7": "I know you like the Alaska cruise, but…",
             "9": "I can see why the Alaska cruise appeals to you. Whale watching would be amazing.",
             "11": "Look, I get the appeal of the cruise. Someone else does the cooking, and whales are hard to beat."},
            {"move": "Comparing cost",
             "7": "The cruise is $5,500, but camping is only $1,600.",
             "9": "The cruise is fifty-five hundred dollars, while the camping trip is sixteen hundred, and that already includes gear.",
             "11": "Start with the price tag: fifty-five hundred versus sixteen hundred, and the camping package even throws in the gear."},
            {"move": "Comparing the experience",
             "7": "In Banff we can do many activities.",
             "9": "Banff gives us far more freedom, whereas on a cruise we'd be tied to the ship's schedule.",
             "11": "On a cruise, we're at the mercy of the ship's itinerary; in Banff, we set our own pace."},
            {"move": "Using their reason",
             "7": "We can see animals in Banff too.",
             "9": "Since you mentioned wildlife, we're actually more likely to see animals up close in the Rockies.",
             "11": "And if wildlife is the draw, the Rockies deliver."},
            {"move": "Closing",
             "7": "So please think about it.",
             "9": "So, what do you say? Shall we go camping?",
             "11": "Honestly, it's the trip the kids will still be talking about in ten years."},
        ],
        "tips": [
            "Use the facts on both cards. Numbers make a comparison persuasive.",
            "Compare, don't just describe: cheaper than, far more flexible, whereas, while, on the other hand.",
            "Talk to the family member directly and respectfully. Persuade; don't attack their choice.",
        ],
    },
}

S6 = {
    "prompt": {
        "title": "A co-worker who is always late",
        "text": ("Your close friend and co-worker, Sam, has been arriving 30 to 40 minutes late almost every day for the "
                 "past month. Your team has missed two deadlines, and your manager has just asked you if you know why the "
                 "work is behind. Choose ONE option and talk to that person."),
        "options": [
            {"name": "Option A (chosen in these samples)",
             "detail": "Talk to Sam. Explain the situation and encourage him to solve the problem before the manager finds out."},
            {"name": "Option B",
             "detail": "Talk to your manager. Explain honestly what has been happening."},
        ],
    },
    "samples": [
        sample(5, 5, 4, 5, 5, """
Um, Sam, hi. Uh, you are late every day. Um, it is a problem. Uh, the manager, he ask me why the work is late. Um, I
don't tell him. But, uh, you need come early. Please. Um, if you have problem, uh, you can tell me. Okay? Uh, thank you.
""", [
            "Talks to the right person and states the problem, but with almost no explanation or reasons.",
            "Abrupt tone (\"you need come early\") and basic errors (\"he ask\", \"I don't tell him\").",
            "Very short, with many pauses.",
        ], "Explain the situation (deadlines, the manager's question), show that you care, and suggest a concrete solution."),
        sample(7, 7, 7, 7, 8, """
Hi Sam, can I talk to you for a minute? I want to tell you something, but please don't be angry. You know, you have
been late a lot this month, and our team missed two deadlines. Today, the manager asked me why the work is behind
schedule. I didn't say anything about you, because you are my friend. But I think you need to fix this problem soon. If
the manager finds out, you can get in big trouble. Is everything okay at home? If you have a problem, maybe I can help
you. Maybe you can start leaving your house earlier.
""", [
            "Covers the situation, the risk and a possible solution, speaking directly to Sam.",
            "A friendly, appropriate tone, though some phrasing is direct (\"you need to fix this problem\").",
            "Adequate vocabulary; the suggestion at the end is a little thin.",
        ], "Soften the message more skilfully, explain why you chose to talk to Sam, and offer a more concrete plan."),
        sample(9, 9, 9, 9, 9, """
Hey Sam, do you have a minute? There's something I need to talk to you about, and I'm only bringing it up because I
care about you. You've been coming in pretty late most mornings this past month, and I think it's starting to catch up
with the team. We've missed two deadlines now. This morning, our manager actually asked me if I knew why we were falling
behind. I didn't mention you, but honestly, I don't think I can keep covering for you much longer. So I really think you
should get ahead of this. If something's going on, with your commute or at home, maybe talk to her yourself and ask for
a flexible schedule. I'd be happy to help you prepare for that conversation. I just don't want you to lose your job over
this.
""", [
            "Tactful and well organized: an opening, the facts, the consequence, a solution and reassurance.",
            "Natural, idiomatic language (catch up with the team, covering for you, get ahead of this).",
            "The solution is concrete and supportive, and the reasons for talking to Sam are clear.",
        ], "For 10+, use even more nuanced, natural phrasing and a more personal, persuasive approach."),
        sample(11, 11, 11, 11, 11, """
Sam, have you got five minutes? I'd rather say this to your face than have you hear it from someone else. Our manager
pulled me aside this morning and asked, point-blank, why we've missed two deadlines. I didn't throw you under the bus,
but we both know the late starts haven't gone unnoticed. It's been most mornings for a month now. I'm not here to
lecture you; you're one of the most reliable people I know, which is exactly why I suspect something's going on. I think
your best move is to be upfront with her before she draws her own conclusions. Managers tend to be a lot more
understanding when you come to them with a plan, say, starting at nine-thirty and staying later. If it helps, I'm happy
to run through it with you over coffee tomorrow. I've got your back; I just can't keep it under wraps forever.
""", [
            "Highly skilful handling of a sensitive conversation: honest, warm and persuasive.",
            "Sophisticated idiom used precisely (point-blank, throw you under the bus, be upfront, keep it under wraps).",
            "A concrete, realistic plan and a strong, reassuring close.",
        ], "Level 12 matches this with completely effortless, natural delivery."),
    ],
    "template": {
        "structure": [
            "Prep (60 s): choose one option. Either can score 12. Note 2 reasons and 1 solution.",
            "0–8 s: address the person and ease into it (\"Do you have a minute?\").",
            "8–25 s: explain the situation honestly and why you're raising it.",
            "25–45 s: show understanding, and give the reasons for your approach.",
            "45–60 s: propose a solution or next step, and reassure them.",
        ],
        "skeleton": """Hi [name], do you have a minute? There's something I need to talk to you about, and I'm bringing it up because [I care / it's important].

[The situation, briefly and factually.]

I understand that [their side], but [why it matters / the consequences].

What I'd suggest is [concrete solution]. I'd be happy to [your offer of help].

I just [reassuring close].""",
        "ladder": [
            {"move": "Opening",
             "7": "Hi Sam, can I talk to you for a minute?",
             "9": "Hey Sam, do you have a minute? I'm only bringing this up because I care about you.",
             "11": "Sam, have you got five minutes? I'd rather say this to your face than have you hear it from someone else."},
            {"move": "Explaining the problem",
             "7": "You have been late a lot this month, and we missed two deadlines.",
             "9": "You've been coming in pretty late most mornings, and I think it's starting to catch up with the team.",
             "11": "We both know the late starts haven't gone unnoticed. It's been most mornings for a month now."},
            {"move": "Being diplomatic",
             "7": "Please don't be angry.",
             "9": "I didn't mention you, but I don't think I can keep covering for you much longer.",
             "11": "I'm not here to lecture you; you're one of the most reliable people I know."},
            {"move": "Suggesting a solution",
             "7": "Maybe you can leave your house earlier.",
             "9": "Maybe talk to her yourself and ask for a flexible schedule.",
             "11": "Managers tend to be a lot more understanding when you come to them with a plan."},
            {"move": "Reassuring",
             "7": "If you have a problem, maybe I can help you.",
             "9": "I just don't want you to lose your job over this.",
             "11": "I've got your back; I just can't keep it under wraps forever."},
        ],
        "tips": [
            "Speak only to the person in your chosen option: talk to them, not about them.",
            "Explain why you chose this approach; that is part of the task.",
            "Soften difficult messages: \"I was wondering if…\", \"I hope you don't mind me saying…\".",
        ],
    },
}

S7 = {
    "prompt": {
        "title": "Should public transit be free?",
        "text": ("Some people think public transit should be free for everyone in Canadian cities. Others think riders "
                 "should continue to pay fares. What is your opinion? Explain your reasons."),
    },
    "samples": [
        sample(5, 5, 5, 5, 5, """
Um, I think, uh, transit is, uh, should be free. Because, um, many people don't have car. And, uh, the ticket is
expensive. Um, for students, uh, it's difficult. Uh, also if bus is free, uh, more people take bus, and, um, less car.
It's good for, uh, environment. Um... but, uh, the city need money, maybe. Uh, but I think free is better. Yes. That's my
opinion.
""", [
            "A clear opinion with two basic reasons, but no examples or development.",
            "Frequent hesitations and self-corrections; only part of the 90 seconds is used.",
            "Simple vocabulary and recurring errors (\"the city need\", missing articles).",
        ], "Give two reasons, each with an example (a price, a city, your experience), and keep talking for the full 90 seconds."),
        sample(7, 7, 7, 7, 8, """
In my opinion, public transit should be free in Canadian cities. I have two main reasons. First, it would help people
who don't have much money. For example, students, seniors and low-income families spend a lot of money on bus passes
every month. In Toronto, a monthly pass is more than one hundred and fifty dollars, and that is a lot for some people.
If transit is free, they can use that money for food or rent. Second, free transit is good for the environment. If
buses and trains are free, more people will leave their cars at home, so there will be less traffic and less pollution.
Some people say the city doesn't have enough money for this. That is true, but I think the government can use taxes,
because it is good for everybody. So, I believe free transit is a good idea.
""", [
            "Clear position, two reasons with examples, and a brief counter-argument.",
            "Fluent and organized, but the structure is formulaic (First, Second, So).",
            "Adequate vocabulary; the rebuttal is a little simple.",
        ], "Develop the counter-argument and rebuttal more fully, and use more precise vocabulary (burden, congestion, subsidize)."),
        sample(9, 9, 9, 9, 10, """
Personally, I believe public transit should be free, or at least much closer to free than it is now. My first reason is
fairness. For many people, like students, seniors and newcomers working entry-level jobs, a monthly pass that costs over
a hundred and fifty dollars is a real burden. Removing fares would put that money back in their pockets and make it
easier for them to get to work, school or medical appointments. My second reason is about traffic and the environment.
If riding the bus cost nothing, a lot of people who currently drive short distances would probably switch, which would
reduce congestion and cut emissions. Cities like Tallinn in Estonia have tried free transit and seen ridership go up
noticeably. Of course, the obvious objection is cost: fares help pay for the system. But I'd argue we already subsidize
roads and parking heavily, so funding transit through taxes isn't that different. Overall, I think the social and
environmental benefits clearly outweigh the cost.
""", [
            "A nuanced position, two well-developed reasons with evidence, and a solid counter-argument and rebuttal.",
            "Precise vocabulary (burden, congestion, cut emissions, subsidize, outweigh).",
            "Well-controlled complex sentences, including conditionals, and smooth cohesion.",
        ], "For 10+, aim for more sophisticated, natural expression and even tighter argumentation."),
        sample(11, 11, 11, 11, 11, """
My view is that fare-free transit is a policy worth pursuing, though it has to be done carefully. The strongest argument,
in my opinion, is equity. Fares hit hardest the people who can least afford them: students, minimum-wage workers,
seniors on fixed incomes. When a monthly pass tops a hundred and fifty dollars, you're effectively taxing people for
getting to work. There's also a compelling environmental case. Every driver we can coax onto a bus or train means less
congestion and lower emissions, and price is one of the few levers that genuinely changes behaviour. Now, critics rightly
point out that fares fund a sizeable share of operating costs, and that crowded, unreliable service won't attract
anyone, free or not. That's a fair concern. But it's really an argument for funding transit properly, not for keeping
fares. We already pour public money into roads without expecting drivers to pay at the point of use. So, on balance,
making transit free, and investing to keep it reliable, is one of the smartest things a Canadian city could do.
""", [
            "Sophisticated argument: a qualified position, a strong rebuttal that reframes the opposing view, and a balanced conclusion.",
            "Precise, idiomatic vocabulary (equity, coax, levers, at the point of use, on balance).",
            "Varied, complex structures used naturally (fronting: \"Fares hit hardest the people who…\").",
        ], "Level 12 combines this with completely effortless, expressive delivery."),
    ],
    "template": {
        "structure": [
            "0–10 s: a clear position (plus a touch of nuance if you have one).",
            "10–40 s: reason 1, with an example or evidence.",
            "40–65 s: reason 2, with an example.",
            "65–80 s: a counter-argument and your rebuttal.",
            "80–90 s: a conclusion that restates your view.",
        ],
        "skeleton": """Personally, I believe [position], [although / as long as ___].

My first reason is [reason]. For instance, [example, number or experience]. This means [impact].

Another reason is [reason]. [Example.] As a result, [impact].

Of course, some people argue that [opposing view]. That's a fair point, but [rebuttal].

Overall, I think [position, rephrased], because [one-line summary].""",
        "ladder": [
            {"move": "Stating your opinion",
             "7": "In my opinion, public transit should be free.",
             "9": "Personally, I believe public transit should be free, or at least much closer to free than it is now.",
             "11": "My view is that fare-free transit is a policy worth pursuing, though it has to be done carefully."},
            {"move": "Giving a reason",
             "7": "First, it would help people who don't have much money.",
             "9": "My first reason is fairness: for many people a monthly pass is a real burden.",
             "11": "The strongest argument, in my opinion, is equity: fares hit hardest the people who can least afford them."},
            {"move": "Giving evidence",
             "7": "In Toronto, a monthly pass is more than $150.",
             "9": "Cities like Tallinn have tried free transit and seen ridership go up noticeably.",
             "11": "Price is one of the few levers that genuinely changes behaviour."},
            {"move": "Answering the other side",
             "7": "Some people say the city doesn't have money. That is true, but…",
             "9": "Of course, the obvious objection is cost. But I'd argue we already subsidize roads heavily.",
             "11": "Critics rightly point out that fares fund a sizeable share of costs. That's a fair concern, but it's really an argument for funding transit properly."},
            {"move": "Concluding",
             "7": "So, I believe free transit is a good idea.",
             "9": "Overall, I think the social and environmental benefits clearly outweigh the cost.",
             "11": "So, on balance, making transit free is one of the smartest things a Canadian city could do."},
        ],
        "tips": [
            "Take a side in your first sentence. Nuance is good; sitting on the fence is not.",
            "90 seconds is long: two developed reasons plus a counter-argument fills it naturally.",
            "Use examples (a city, a number, your own experience) to make reasons concrete.",
        ],
    },
}

S8 = {
    "prompt": {
        "title": "An unusual bike",
        "text": ("You are in a store and see the unusual item described below. Call your friend Alex, who loves cycling "
                 "and works from home. Describe the item so Alex can picture it, and say whether you think Alex should buy it."),
        "scene": ("A road bike with a bright yellow frame. A small wooden desk about the size of a laptop is attached to the "
                  "handlebars, with a fold-up laptop stand and a cup holder in one corner. Over the back wheel, a rack holds a "
                  "small solar panel for charging devices. The price tag says $899."),
    },
    "samples": [
        sample(5, 5, 4, 5, 5, """
Hi, um, I see a very, uh, strange bike. Uh, it is yellow. Um, on the front, there is a table. Small table, uh, wood. For
computer. Uh, and a, um, cup place. And on the back, uh, solar. Um, it is eight hundred, uh, ninety-nine dollar. Um, I
think, uh, maybe you buy it. Because you like bike. Okay.
""", [
            "Names the main parts, but the listener couldn't really picture where they are or how big they are.",
            "Vocabulary gaps (\"cup place\", \"solar\") and basic errors.",
            "A weak recommendation, and lots of hesitation.",
        ], "Describe size, shape, colour, materials and where each part is, then give a recommendation with a reason linked to Alex."),
        sample(7, 7, 7, 7, 8, """
Hi Alex, I'm at the sports store and I see a really strange bike. I think you will like it. It's a normal bike, but it's
bright yellow, and on the front, there is a small wooden desk on the handlebars. You can put your laptop on it, and
there's also a cup holder for your coffee. On the back, over the back wheel, there is a solar panel. I think it can
charge your laptop or phone. The price is eight hundred ninety-nine dollars. I think you should buy it because you love
cycling and you work from home, so you can work outside. But maybe it's too expensive. What do you think?
""", [
            "Clear description of the main features and their positions, plus a recommendation linked to Alex.",
            "Fluent, with simple but accurate language.",
            "Little detail on size or shape; the recommendation is a bit tentative.",
        ], "Help the listener picture it (compare sizes to familiar objects), explain how it works, and give a confident recommendation."),
        sample(9, 9, 9, 9, 9, """
Hey Alex, you're not going to believe what I just found at the bike shop. It's like it was made for you. Picture a
regular road bike, but painted this really bright, almost neon yellow. Mounted on the handlebars, there's a little
wooden desk, about the size of a laptop, with a fold-up stand so you can tilt the screen. Right next to it, there's a
built-in cup holder, so you could have your coffee while you work. And here's the clever part: over the back wheel,
there's a rack with a small solar panel that charges your devices while the bike's parked in the sun. It's eight hundred
and ninety-nine dollars, which isn't cheap, but since you cycle every day and you've been complaining about being stuck
at your kitchen table, I honestly think it'd be worth it.
""", [
            "Easy to picture: overall look first, then each feature with its position and size.",
            "Precise, natural vocabulary (mounted on, fold-up stand, built-in, the clever part).",
            "A convincing recommendation tied to Alex's situation.",
        ], "For 10+, use even more vivid, exact description and a more nuanced recommendation."),
        sample(11, 11, 11, 11, 11, """
Alex, I'm standing in front of the most ridiculous, and possibly brilliant, bike I've ever seen, and I immediately
thought of you. Imagine a sleek road bike with a canary-yellow frame. Where you'd normally have just handlebars,
someone's bolted on a compact wooden desk, roughly the width of a laptop, with an adjustable stand that props the
screen at eye level. There's even a little cup holder carved into the corner. The real showstopper, though, is at the
back: a slim solar panel mounted on the rear rack, which, according to the tag, keeps your laptop and phone topped up
while the bike sits in the sun. It's going for eight ninety-nine. Now, I wouldn't recommend typing while you're
pedalling, but for someone who works remotely and spends every spare minute on two wheels, it could turn any park bench
into an office. Honestly, I'd say go for it.
""", [
            "A vivid, well-sequenced description; the listener could sketch the bike from it.",
            "Sophisticated, precise vocabulary (sleek, canary-yellow, bolted on, showstopper, topped up).",
            "A witty, nuanced recommendation that is clearly tailored to Alex.",
        ], "Level 12 combines this with completely effortless, expressive delivery."),
    ],
    "template": {
        "structure": [
            "0–8 s: the hook: who you're calling and what you've found.",
            "8–40 s: describe it so they can picture it: overall shape, size and colour → the parts and features → materials.",
            "40–52 s: what it does or how it works.",
            "52–60 s: your recommendation, with a reason linked to the listener.",
        ],
        "skeleton": """Hi [name], you won't believe what I just found at [place]. It made me think of you.

Picture a [basic object], but [the unusual part]. It's about [size], made of [material], and it's [colour].

On the [part], there's [feature], and next to it, [feature].

The clever part is [what makes it unusual / how it works].

It costs [price]. Since you [listener's need], I think [recommendation].""",
        "ladder": [
            {"move": "The hook",
             "7": "Hi Alex, I'm at the store and I see a strange bike.",
             "9": "Hey Alex, you're not going to believe what I just found at the bike shop.",
             "11": "Alex, I'm standing in front of the most ridiculous, and possibly brilliant, bike I've ever seen."},
            {"move": "Shape and colour",
             "7": "It's a normal bike, but it's bright yellow.",
             "9": "Picture a regular road bike, but painted this really bright, almost neon yellow.",
             "11": "Imagine a sleek road bike with a canary-yellow frame."},
            {"move": "Features and position",
             "7": "There is a small wooden desk on the handlebars.",
             "9": "Mounted on the handlebars, there's a little wooden desk, about the size of a laptop.",
             "11": "Someone's bolted on a compact wooden desk with an adjustable stand that props the screen at eye level."},
            {"move": "Recommendation",
             "7": "I think you should buy it because you love cycling.",
             "9": "It isn't cheap, but since you cycle every day, I honestly think it'd be worth it.",
             "11": "For someone who works remotely and spends every spare minute on two wheels, it could turn any park bench into an office."},
        ],
        "tips": [
            "Your listener can't see it: give size (compared with familiar things), shape, colour, material and where each part is.",
            "Follow the last instruction in the task exactly (recommend it or not, say why it's a good gift, and so on).",
            "End with a reason that connects to the person you're talking to.",
        ],
    },
}

SPEAKING_GUIDE_2 = {"s5": S5, "s6": S6, "s7": S7, "s8": S8}
