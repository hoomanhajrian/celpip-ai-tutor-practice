"""Writing: illustrative samples at levels 5, 7, 9 and 11, plus templates.

Written for this app to show the typical features of each level. They are not official CELPIP
samples, and their levels are careful estimates using the rubric in app/rubrics/writing.md.
Scores are per dimension: content_coherence, vocabulary, readability, task_fulfillment.
"""


def sample(level, cc, voc, read, tf, text, why, nxt):
    return {"target": level, "scores": {"content_coherence": cc, "vocabulary": voc, "readability": read,
                                        "task_fulfillment": tf}, "text": text.strip(), "why": why, "next": nxt}


W1 = {
    "prompt": {
        "title": "A problem with a new washing machine",
        "text": (
            "You recently bought a new washing machine from an appliance store. It was delivered last week, "
            "but it has already stopped working properly.\n\n"
            "Write an email to the store's customer service department in about 150–200 words. "
            "Your email should do the following things:\n"
            "- Describe the problem with the washing machine.\n"
            "- Explain how the problem has affected you.\n"
            "- Say what you would like the store to do."
        ),
    },
    "samples": [
        sample(5, 5, 5, 4, 5, """
Hello,

I buy a washing machine in your store and it come to my home last week. But now it is not working good. When the washing is finish, the water is not going out and the clothes is very wet. Also it make a big noise.

This is big problem for me. I have two kids and I wash clothes every day. Now I must go to laundromat and pay money, two times this week. It take long time and I am tired.

Please you can fix my machine or change for new one. I wait your answer.

Thank you
Ali
""", [
            "All three bullet points are touched, but each in only one or two sentences with no specific details (no dates, model or amounts).",
            "Frequent errors in basic grammar: verb tense (\"I buy\", \"it come\"), agreement (\"the clothes is\", \"it make\") and word forms (\"is finish\").",
            "Vocabulary is basic and sometimes imprecise (\"not working good\", \"big problem\", \"change for new one\").",
            "The tone is too casual for a store's customer service (\"Hello\", \"I wait your answer\"), and at about 100 words it is well under the required 150.",
        ], "Use the past tense consistently, add concrete details (dates, what exactly happens, how much it cost you), write at least 150 words, and use a formal greeting and closing."),
        sample(7, 7, 7, 7, 8, """
Dear Customer Service,

I am writing about the washing machine that I bought from your store on May 3. It was delivered last Tuesday, but since yesterday it does not work properly. When the cycle is finished, the water does not drain, so my clothes stay very wet. Also, the machine makes a loud noise when it spins.

This problem has caused me a lot of trouble. I have two young children, so I need to do laundry almost every day. This week I had to go to the laundromat two times, and it cost me about $25. It also took many hours of my free time.

I would like you to send a technician to repair the machine as soon as possible. If it is not possible to repair it, please give me a new machine. I also hope you can pay me back for the laundromat.

I look forward to hearing from you.

Sincerely,
Ali Rahimi
""", [
            "The purpose is clear and every bullet point has its own paragraph with some relevant detail (the date, the drain problem, $25).",
            "Organization is logical, but the linking is basic and repetitive (\"Also\", \"so\", \"It also\").",
            "Vocabulary is adequate but general (\"a lot of trouble\", \"many hours\", \"pay me back\"); there are a few slips, such as \"since yesterday it does not work\" (has not been working) and \"two times\" (twice).",
            "The tone is appropriately polite and formal, and the request is clear.",
        ], "Replace general words with precise ones (inconvenient, reimburse, malfunction), vary sentence structure, and explain why your request is reasonable (e.g. the machine is under warranty)."),
        sample(9, 9, 9, 9, 10, """
Dear Customer Service Team,

I am writing regarding a Maytag washing machine (order #48213) that I purchased from your Brampton location on May 3 and that was delivered on May 10. Unfortunately, after only a week of use, the machine has stopped draining properly. At the end of every cycle, several centimetres of water remain in the drum, and the spin cycle now produces a loud grinding noise.

This malfunction has been extremely inconvenient for my family. With two young children, we need to do laundry almost daily, so I have had to make three trips to a laundromat, spending approximately $30 and several hours I would normally spend with my kids. I am also concerned that the standing water could eventually leak and damage our floor.

Given that the machine is brand new and still under warranty, I would appreciate it if you could arrange for a technician to inspect it within the next few days. If the problem cannot be fixed, I would like a replacement unit, as well as reimbursement for my laundromat expenses.

Thank you for your prompt attention to this matter.

Sincerely,
Ali Rahimi
""", [
            "Specific, believable details (order number, dates, \"several centimetres of water\", $30) make every point convincing.",
            "Effects are explained with consequences (time with the children, possible floor damage), not just listed.",
            "A good range of precise vocabulary (malfunction, reimbursement, under warranty, standing water) used accurately.",
            "Complex sentences are controlled; the request is polite, specific, justified and includes a fallback option.",
        ], "For 10+, make the writing more natural and concise, with more varied and idiomatic phrasing and smoother transitions between ideas."),
        sample(11, 11, 11, 11, 12, """
Dear Customer Care Team,

I am writing about the Maytag front-load washer (order #48213) delivered to my home on May 10. Barely a week after installation, it has developed a fault that makes it almost unusable: the drum no longer drains fully, leaving clothes saturated at the end of every cycle, and the spin cycle has started emitting a harsh grinding sound.

For a household with two toddlers, a working washer is hardly a luxury. Over the past week I have made three trips to a laundromat, which has cost roughly $30 and, more significantly, evenings I would otherwise have spent with my children. I am also uneasy about the standing water, as a slow leak could easily damage the laminate flooring in our laundry room.

Since the unit is brand new and fully covered by the manufacturer's warranty, I would ask you to send a certified technician by the end of this week. Should a repair prove impractical, I would expect a replacement of the same model, along with reimbursement of my laundromat costs, for which I can provide receipts.

I appreciate your help and look forward to a prompt resolution.

Kind regards,
Ali Rahimi
""", [
            "Ideas flow seamlessly; each paragraph builds a persuasive case, and the effects are prioritized (\"more significantly\").",
            "Sophisticated, precise vocabulary used naturally: saturated, emitting a harsh grinding sound, hardly a luxury, uneasy, impractical.",
            "Varied structures used with full control, including an inverted conditional (\"Should a repair prove impractical\").",
            "Register is exactly right: firm but courteous, with a clear deadline and an offer of evidence (receipts).",
        ], "At this level, keep the same precision under time pressure; level 12 adds complete consistency and effortless, flawless style."),
    ],
    "template": {
        "structure": [
            "Greeting that matches the recipient (formal: \"Dear Mr. Lee,\" · semi-formal: \"Hi Ms. Tran,\" · informal: \"Hi Jordan,\").",
            "Opening (1–2 sentences): why you are writing, with a specific reference (item, date, notice).",
            "Paragraph for bullet 1: the facts, with 2–3 specific details (dates, amounts, names, places).",
            "Paragraph for bullet 2: explanation or effects, each with a consequence.",
            "Paragraph for bullet 3: a specific, polite request with a deadline or an alternative.",
            "Closing line and sign-off that match the register. Aim for 170–190 words in 5–6 short paragraphs.",
        ],
        "skeleton": """Dear [Mr./Ms. Last name / Customer Service Team],

I am writing regarding [specific subject: the ___ I purchased on DATE / the notice posted on DATE].

On [date], [what happened, with two specific details]. Unfortunately, [the problem], and [a second detail that shows how serious it is].

This has been [quite / extremely] [inconvenient / stressful / costly] for me. [Effect 1 with a concrete example]. In addition, [effect 2], which [consequence].

I would therefore appreciate it if you could [specific action] by [deadline]. If that is not possible, [reasonable alternative]. [Offer: I can provide receipts / I am available after 5 p.m.]

Thank you for your attention to this matter. I look forward to [hearing from you / a prompt resolution].

Sincerely,
[Full name]""",
        "ladder": [
            {"move": "Stating the purpose",
             "7": "I am writing about the washing machine I bought.",
             "9": "I am writing regarding the washer (order #48213) that I purchased from your Brampton store on May 3.",
             "11": "I am writing about the front-load washer delivered on May 10, which developed a fault barely a week after installation."},
            {"move": "Describing the problem",
             "7": "It does not work well and it makes a loud noise.",
             "9": "The machine has stopped draining properly, and the spin cycle now produces a loud grinding noise.",
             "11": "The drum no longer drains fully, leaving clothes saturated, and the spin cycle has started emitting a harsh grinding sound."},
            {"move": "Explaining the effect",
             "7": "This is a big problem for me because I have two kids.",
             "9": "This malfunction has been extremely inconvenient, as I have had to make three trips to a laundromat.",
             "11": "For a household with two toddlers, a working washer is hardly a luxury."},
            {"move": "Making a request",
             "7": "Please fix it or give me a new one.",
             "9": "I would appreciate it if you could arrange for a technician to inspect it within the next few days.",
             "11": "Should a repair prove impractical, I would expect a replacement of the same model, along with reimbursement of my costs."},
            {"move": "Closing",
             "7": "Thank you. Please answer me soon.",
             "9": "Thank you for your prompt attention to this matter.",
             "11": "I appreciate your help and look forward to a prompt resolution."},
            {"move": "Informal opening (to a friend)",
             "7": "Hi Jordan, how are you? I want to tell you something.",
             "9": "Hi Jordan, I hope you're doing well! I wanted to fill you in on something.",
             "11": "Hey Jordan, hope life's treating you well. I've got a bit of news I've been dying to share."},
        ],
        "tips": [
            "Give each bullet point its own paragraph, in the same order as the task, so the reader can tick them off.",
            "Match the register to the recipient: a manager or company is formal (no contractions); a friend can be warm and casual.",
            "Invent concrete details (dates, amounts, names). Vague content limits your Task Fulfillment score.",
            "Aim for 170–190 words. Under 150 loses marks; going well over 200 adds risk without adding points.",
            "Keep 3 minutes to proofread for articles (a/an/the), verb tenses and subject–verb agreement.",
        ],
    },
}

W2 = {
    "prompt": {
        "title": "Survey: what to build on an empty downtown lot",
        "text": (
            "Your city has received funding to improve an empty lot downtown and is asking residents which option they prefer.\n\n"
            "Choose the option that you prefer. Explain the reasons for your choice. Write about 150–200 words."
        ),
        "options": [
            {"name": "Option A: A parking garage",
             "detail": "A four-level garage with 400 spaces, which would reduce traffic from drivers looking for street parking."},
            {"name": "Option B: A public park",
             "detail": "A green space with trees, a playground and a small outdoor stage for free community events."},
        ],
    },
    "samples": [
        sample(5, 5, 4, 5, 5, """
I choose Option B, the park.

I think park is better for people. Downtown have many building and no much green place. People can go to park and relax after work. Children can play in playground, it is good for health of children.

Also the stage is good idea. We can see free music and show. Many people not have money for concert so this is good for them.

Parking garage is not good because more car come to downtown and more pollution. I don't like it.

So I choose park. Thank you.
""", [
            "The choice is clear and there are three relevant reasons, but each is stated briefly without development or examples.",
            "Frequent grammar errors (\"Downtown have\", \"no much\", \"Many people not have\") and missing articles (\"go to park\").",
            "Vocabulary is very simple and repeated (good, many, people).",
            "At under 100 words it is far below the required 150, and \"Thank you\" is out of place in a survey response.",
        ], "Develop each reason with an example, fix articles and verb forms, and reach at least 150 words."),
        sample(7, 7, 7, 7, 8, """
I prefer Option B, the public park, for several reasons.

First, there are not many green spaces in our downtown area. Most of the area is buildings and roads, so people do not have a place to relax outside. A park with trees would make the downtown more beautiful and healthier. Office workers could eat lunch there and families could spend time together on weekends.

Second, the playground is important for children. Many families live in apartments downtown and their children does not have a yard to play in. A playground would give them a safe place to be active.

Finally, the outdoor stage could be used for free concerts and festivals. This would bring the community together and also help to local businesses, because more people would come downtown.

I understand that parking is a problem, but I think a garage would only bring more cars. For these reasons, I believe the park is the better choice.
""", [
            "A clear choice with three relevant, reasonably developed reasons and a brief acknowledgement of the other option.",
            "The structure is easy to follow but formulaic (First, Second, Finally).",
            "Vocabulary is adequate but general (beautiful, important, bring the community together).",
            "A few errors (\"their children does not\", \"help to local businesses\") that do not affect understanding.",
        ], "Replace one of the three reasons with deeper support for the other two, use more precise vocabulary, and turn the last paragraph into a real concession and rebuttal."),
        sample(9, 9, 9, 9, 9, """
I would strongly encourage the city to choose Option A, the parking garage.

The main reason is that the shortage of parking downtown has become a serious problem for both residents and businesses. On weekends, drivers often circle the same blocks for fifteen minutes or more looking for a spot, which not only wastes time but also adds to congestion and air pollution. A 400-space garage would take many of these vehicles off the streets almost immediately.

In addition, easier parking would directly benefit local shops and restaurants. Several small businesses on Main Street have closed in the past two years, and their owners frequently mentioned that customers preferred suburban malls with free parking. A convenient garage could help reverse this trend and keep our downtown economically healthy.

Admittedly, a park would offer valuable green space, and I would love to see more trees downtown. However, Riverside Park is only a ten-minute walk away, whereas there is currently no practical alternative for drivers. For these reasons, I believe the parking garage is the more urgent and practical investment.
""", [
            "This sample chooses the other option to show that either choice can score highly; what matters is the support.",
            "Two reasons, each developed with specific, local evidence (circling for fifteen minutes, closed businesses on Main Street).",
            "An effective concession and rebuttal (\"Admittedly… However… whereas…\") shows mature reasoning.",
            "Precise vocabulary (congestion, reverse this trend, economically healthy) and well-controlled complex sentences.",
        ], "For 10+, aim for more natural, idiomatic phrasing and an even sharper, more vivid argument."),
        sample(11, 11, 11, 11, 11, """
I would urge the city to choose Option B and turn the lot into a public park.

Downtown is currently a patchwork of concrete, glass and asphalt, and residents have almost nowhere to pause outdoors. A well-designed park would change that overnight: office workers could take their lunch outside, seniors could enjoy a shaded bench, and the hundreds of children living in nearby condo towers would finally have a playground within walking distance rather than a car ride away.

The outdoor stage is, in my view, the most compelling feature. Free concerts, outdoor movie nights and cultural festivals would draw people downtown in the evenings and on weekends, which is precisely when local restaurants and shops need the business. In other words, the park would support the local economy without encouraging more traffic.

I recognize that parking can be frustrating, but building a 400-space garage would ultimately invite more cars into an area that is already congested. A park, by contrast, is an investment in the community's well-being that will pay off for decades.
""", [
            "Vivid, precise language (\"a patchwork of concrete, glass and asphalt\", \"within walking distance rather than a car ride away\").",
            "Each reason is developed persuasively, and the economic argument cleverly answers the parking side's strongest point.",
            "Seamless cohesion (\"In other words\", \"by contrast\") and varied sentence structures with no errors.",
            "A confident, appropriate tone throughout; the conclusion adds a final persuasive idea rather than repeating.",
        ], "Level 12 shows the same quality with complete consistency and an effortless, distinctive style."),
    ],
    "template": {
        "structure": [
            "Opening: state your choice (Option A or B) in the first sentence. No greeting or sign-off is needed.",
            "Reason 1 with specific support (an example, a number or a personal experience).",
            "Reason 2 with specific support.",
            "Concession and rebuttal: admit one real strength of the other option, then show why yours is still better.",
            "Conclusion: restate your choice in new words. Aim for 170–190 words.",
        ],
        "skeleton": """I [strongly] prefer Option [A/B], [name], because [one-line summary of your main reason].

The main reason is that [reason 1]. For example, [specific example or number]. As a result, [benefit for the community].

In addition, [reason 2]. [Personal experience or concrete detail.] This means that [consequence].

Admittedly, Option [other] would [its real advantage]. However, [why that matters less, or another way to solve it], whereas [why your option is still needed].

For these reasons, I believe [your option, rephrased] is the [better / more practical / more valuable] choice for [our city / building / company].""",
        "ladder": [
            {"move": "Stating your choice",
             "7": "I choose Option B, the park.",
             "9": "I would strongly encourage the city to choose Option A, the parking garage.",
             "11": "I would urge the city to choose Option B and turn the lot into a public park."},
            {"move": "Giving a reason",
             "7": "First, there are not many green spaces downtown.",
             "9": "The main reason is that the shortage of parking has become a serious problem for both residents and businesses.",
             "11": "Downtown is currently a patchwork of concrete, glass and asphalt, and residents have almost nowhere to pause outdoors."},
            {"move": "Supporting with an example",
             "7": "For example, office workers can eat lunch there.",
             "9": "On weekends, drivers often circle the same blocks for fifteen minutes or more looking for a spot.",
             "11": "The hundreds of children in nearby condo towers would finally have a playground within walking distance rather than a car ride away."},
            {"move": "Conceding and rebutting",
             "7": "I understand that parking is a problem, but a garage brings more cars.",
             "9": "Admittedly, a park would offer valuable green space. However, Riverside Park is only a ten-minute walk away.",
             "11": "I recognize that parking can be frustrating, but a 400-space garage would ultimately invite more cars into an area that is already congested."},
            {"move": "Concluding",
             "7": "For these reasons, the park is better.",
             "9": "For these reasons, I believe the garage is the more urgent and practical investment.",
             "11": "A park, by contrast, is an investment in the community's well-being that will pay off for decades."},
        ],
        "tips": [
            "Choose in the first sentence and never sit on the fence. Either option can score 12.",
            "Two well-developed reasons beat four thin ones.",
            "A short concession and rebuttal is the quickest way to show level-9+ reasoning.",
            "Use a semi-formal tone. A survey response does not need \"Dear…\" or \"Thank you\".",
            "Pick the option you can support with the most concrete detail, not necessarily your real preference.",
        ],
    },
}

WRITING_GUIDE = {"w1": W1, "w2": W2}
