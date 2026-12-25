"""FSI Cantonese Basic Course, Volume 1 (1970), Lesson 7: at the grocery (pp. 152-175).

A customer buys beef, pork, fruit and sugar from a grocery clerk. The grammar
is 啲 as the plural and mass measure (呢啲, 嗰啲), mass nouns counted by
standard measures (斤 磅 碼 包), money measures (個 for dollars with dimes,
毫子 for dimes, 半 for a half), 'price + measure' for 'per' and 'each',
點賣 'how much do they sell for', and the emphatic frame 係…嚟㗎.
Source sections: Basic Conversation, Pronunciation (tone drills not converted;
the 買/賣 tone contrast is), Notes 1-6, Drills 1-16, Say It in Cantonese.
Not converted: the classroom phrases on p. 152 (they need words taught later)
and Drill 13 (話 'did you say?', not yet taught).
"""
CHAPTER = 7
UNIT = {
    "mainUnitId": "main-1", "number": 7, "title": "FSI 7 — At the grocery",
    "level": "foundation", "sourceCourse": "FSI Cantonese Basic Course, Volume 1 (1970)",
    "sourceLessonNumber": 7, "sourcePages": "152-175",
    "description": ("Vocabulary-first conversion of FSI Lesson 7: buying meat, fruit and groceries by the catty "
                    "and pound, prices with dollars and dimes, and 啲 for 'some' and 'the'. Covers the Basic "
                    "Conversation, Notes 1-6, Drills 1-16 and Say It in Cantonese."),
}

WORDS = {
    "伙記": ("fo2 gei3", "shop assistant; clerk", "noun", "FSI fógei."),
    "嚟㗎": ("lai4 gaa3", "particles stressing the noun in a question: what in the world is…?", "particle"),
    "嚟嘅": ("lai4 ge3", "particles stressing the noun in the answer: it is a…", "particle"),
    "牛肉": ("ngau4 juk6", "beef", "noun"),
    "豬肉": ("zyu1 juk6", "pork", "noun"),
    "愛": ("oi3", "want; want to have", "verb",
          "FSI oi / ngoi. Most speakers today say 要 jiu3 here; kept as in FSI. Tutor to advise."),
    "斤": ("gan1", "catty (about 600 g)", "classifier"),
    "銀錢|ngan4 cin2": ("ngan4 cin2", "dollar (in a price with dimes); money", "noun",
                       "FSI ngàhnchín. The shared lexicon has ngan2 cin2; tutor to confirm."),
    "賣": ("maai6", "sell", "verb"),
    "點=w:點:how": ("dim2", "how", "adverb"),
    "毫子": ("hou4 zi2", "ten cents (a dime)", "classifier"),
    "毫": ("hou4", "ten cents (inside a price: six and a half dimes = 65 cents)", "classifier",
          "FSI luhk hòuh bun jí; this conversion says 六毫半 (without 子)."),
    "半": ("bun3", "half", "number"),
    "一樣": ("jat1 joeng6", "the same", "adjective"),
    "糖": ("tong4", "sugar", "noun"),
    "磅": ("bong6", "pound (weight)", "classifier"),
    "魚": ("jyu2", "fish", "noun"),
    "雞": ("gai1", "chicken", "noun"),
    "隻": ("zek3", "measure word for chickens, shoes, socks and ships", "classifier"),
    "包": ("baau1", "pack; packet", "classifier"),
    "煙仔": ("jin1 zai2", "cigarette", "noun", "FSI yīnjái."),
    "碼": ("maa5", "yard (length)", "classifier"),
    "布": ("bou3", "cloth; fabric", "noun"),
    "本": ("bun2", "measure word for books", "classifier"),
    "書": ("syu1", "book", "noun"),
    "呢": ("ni1", "this (before a measure word)", "determiner"),
    "呢|ne1": ("ne1", "particle: and...? what about...? (softens a question)", "particle", "FSI nē."),
    "同": ("tung4", "and (joining two nouns)", "conjunction"),
    "嗰啲": ("go2 di1", "those; that (for mass nouns)", "determiner"),
}

WORDS_FIRST = ("New words first: listen, repeat, then say each word from its meaning.",
               "First the new words. Listen and repeat, then say each word from its meaning.")
ROLE = ("Role-play. Say each turn aloud in Cantonese, then reveal the answer to check.",)


def sessions(c, Session):
    out = []

    # ---- Session 1: what's this? beef and pork (BC 1-8; Notes 1-4) ----------------------
    s = Session(c, 7, 1, "Beef or pork?",
                "Ask what something is, say what you want, and ask the price per catty.",
                ["Ask 'what is this?' at a grocery counter.", "Ask how much per catty, and order two catties."],
                ["Use 呢啲 for 'this' or 'these' with meat and other mass nouns.",
                 "Put the measure after a price for 'per': 幾多錢斤?"])
    s.explain("FSI Lesson 7. A customer is at the meat counter of a grocery store. Today: what is this, "
              "beef or pork, and how much per catty?",
              "Lesson seven. A customer is at the meat counter of a grocery store. "
              "In this session: what is this, beef or pork, and how much per catty?")
    s.explain(*WORDS_FIRST)
    s.word("伙記", "It means a shop assistant, or clerk.")
    s.review("買")
    s.build("買 咩嘢 呀 ？", "What will you have?", "Build what the clerk says: what will you have?")
    s.review("啲")
    s.build("呢 啲 係 咩嘢 呀 ？", "What's this?")
    s.word("嚟㗎", "With is, before it, it stresses the noun: what in the world is this?")
    s.build("呢 啲 係 咩嘢 嚟㗎 ？", "What's this?", "Build the customer's question, with stress on what: what is this?")
    s.word("牛肉", "It means beef.")
    s.build("呢 啲 係 牛肉 。", "This is beef.")
    s.word("愛", "It means want, or want to have.")
    s.word("呢|ne1", "At the end of a question it softens it. After a noun alone it means: and what about...?")
    s.build("你 愛 唔 愛 呢|ne1 ？", "Do you want some?")
    s.word("豬肉", "It means pork.")
    s.build("唔 愛 ， 我 想 愛 啲 豬肉 。", "No, I don't; I want some pork.")
    s.explain("啲 is the measure for 'some' and for plurals: 啲豬肉 'some pork', 呢啲 'this (meat)' or "
              "'these'. 愛唔愛呢? 'want or not?' FSI uses 愛 oi3 here; today you will more often hear 要.",
              "This measure word means some, or the. With this in front, it means this, or these.",
              "Want, or not want, makes the question. Today people often use a different verb for want here.")
    s.word("斤", "It means a catty, about six hundred grams.")
    s.build("幾多 錢 斤 呀 ？", "How much is it per catty?")
    s.word("銀錢|ngan4 cin2", "It means dollars, after a price with dimes: four dollars sixty.")
    s.build("呢 啲 四 個 六 銀錢=w:銀錢:ngan4-cin2 斤 。", "This is $4.60 per catty.")
    s.explain("Prices with dimes: 四個六 = $4.60 (four dollars, six dimes). 個 is the dollar measure here, "
              "and the price comes before the unit: 四個六銀錢斤 '$4.60 a catty'.",
              "A price with dimes: four, the dollar measure word, six. That is four dollars sixty.",
              "The price comes first and the unit last: four dollars sixty, per catty.")
    s.build("畀 兩 斤 我 啦 。", "Please give me two catties.")
    s.listen("呢 啲 係 牛肉 。", "This is beef.")
    s.explain(*ROLE)
    s.say("You are the clerk. Ask the customer what she will have.", "買 咩嘢 呀 ？", "What will you have?")
    s.say("As the customer, ask what this is.", "呢 啲 係 咩嘢 嚟㗎 ？", "What's this?")
    s.say("As the clerk, say it is beef, and ask if she wants some.", "呢 啲 係 牛肉 。 你 愛 唔 愛 呢|ne1 ？",
          "This is beef. Do you want some?")
    s.say("As the customer, say no: you want some pork. Ask how much per catty.",
          "唔 愛 ， 我 想 愛 啲 豬肉 。 幾多 錢 斤 呀 ？", "No, I want some pork. How much per catty?")
    s.say("As the clerk, say it is four dollars sixty a catty.", "呢 啲 四 個 六 銀錢=w:銀錢:ngan4-cin2 斤 。", "This is $4.60 per catty.")
    s.say("As the customer, ask for two catties.", "畀 兩 斤 我 啦 。", "Please give me two catties.")
    s.character("豬肉")
    s.character("斤")
    out.append(s)

    # ---- Session 2: fruit and sugar (BC 9-15; Note 5; buy and sell) ------------------------
    s = Session(c, 7, 2, "Oranges, apples and sugar",
                "Ask what fruit sells for, say 'the same', and buy sugar by the pound.",
                ["Ask how much the oranges sell for.", "Give prices under a dollar, and 'per pound'."],
                ["點賣? 'how do they sell?'", "毫子 for dimes; 半 for a half: 六毫半 = 65 cents.",
                 "Tell 買 maai5 (buy) from 賣 maai6 (sell) by the tone."])
    s.explain("At the fruit counter: oranges, apples, and then sugar.",
              "Now the customer goes over to the fruit counter.")
    s.explain(*WORDS_FIRST)
    s.word("賣", "It means sell.")
    s.explain("買 maai5 'buy' rises from low; 賣 maai6 'sell' stays low and level. Listen and compare.",
              "Buy and sell differ only in tone. Buy rises; sell stays low and level. Listen and compare.")
    s.listen("買", "buy")
    s.listen("賣", "sell")
    s.word("點=w:點:how", "It means how.", new_meaning=True)
    s.build("啲 橙 點=w:點:how 賣 呢|ne1 ？", "What do the oranges sell for?")
    s.word("毫子", "It means ten cents, a dime.")
    s.build("五 毫子 個 。", "Fifty cents each.")
    s.build("啲 蘋果 呢|ne1 ？", "And the apples?")
    s.word("一樣", "It means the same.")
    s.build("一樣 ， 五 毫子 個 。", "The same: fifty cents each.")
    s.word("糖", "It means sugar.")
    s.word("磅", "It means a pound, in weight.")
    s.build("我 都 想 買 兩 磅 糖 。", "I also want to buy two pounds of sugar.")
    s.build("幾多 錢 磅 呀 ？", "How much is it per pound?")
    s.word("毫", "It is ten cents, inside a price: six tens and a half is sixty five cents.")
    s.word("半", "It means half.")
    s.build("六 毫 半 磅 。", "65 cents a pound.")
    s.explain("Money under a dollar uses 毫子 'dime': 五毫子 = 50 cents. 半 'half' after a measure adds half of "
              "it: 六毫半 = 65 cents, 三個半 = $3.50. FSI says 六毫半子; 六毫半 is common today.",
              "Under a dollar, count in dimes: five dimes is fifty cents.",
              "Half, after a measure, adds half of it: six dimes and a half is sixty five cents.")
    s.listen("一樣 ， 五 毫子 個 。", "The same: fifty cents each.")
    s.explain(*ROLE)
    s.say("Ask what the oranges sell for.", "啲 橙 點=w:點:how 賣 呢|ne1 ？", "What do the oranges sell for?")
    s.say("As the clerk, say fifty cents each.", "五 毫子 個 。", "Fifty cents each.")
    s.say("Ask about the apples.", "啲 蘋果 呢|ne1 ？", "And the apples?")
    s.say("As the clerk, say the same price.", "一樣 ， 五 毫子 個 。", "The same: fifty cents each.")
    s.say("Say you also want two pounds of sugar, and ask the price per pound.",
          "我 都 想 買 兩 磅 糖 。 幾多 錢 磅 呀 ？", "I also want two pounds of sugar. How much per pound?")
    s.say("As the clerk, say sixty five cents a pound.", "六 毫 半 磅 。", "65 cents a pound.")
    s.character("賣")
    s.character("糖")
    out.append(s)

    # ---- Session 3: fish, chickens and cigarettes (Notes 1-3; Drills 1-3) -------------------
    s = Session(c, 7, 3, "Fish, chickens and cigarettes",
                "Use 啲 for 'the' and 'some', and the measures for chickens and packets.",
                ["Ask the price of fish or chicken per catty.", "Say a price like $1.20 a pack."],
                ["啲 replaces any individual measure when there is no number: 啲橙, 啲遮.",
                 "After a number, use the noun's own measure: 兩隻雞, not 兩啲雞.",
                 "For $1.10 to $1.90, leave out 一: 個二 = $1.20."])
    s.explain("More shopping, and more about 啲.", "More shopping, and more about the measure word for some.")
    s.explain(*WORDS_FIRST)
    s.word("魚", "It means fish.")
    s.build("呢 啲 魚 幾多 錢 斤 呀 ？", "How much is this fish per catty?")
    s.build("呢 啲 魚 三 個 四 銀錢=w:銀錢:ngan4-cin2 斤 。", "This fish is $3.40 a catty.")
    s.word("雞", "It means chicken.")
    s.word("隻", "It is the measure word for chickens, shoes and socks.")
    s.build("呢 兩 隻 雞 四 蚊 斤 。", "These two chickens are $4 a catty.")
    s.explain("啲 'some, the' replaces any individual measure: 嗰把遮 'that umbrella', 嗰啲遮 'those umbrellas'. "
              "After a number, use the noun's own measure: 兩隻雞 'two chickens', never 兩啲雞.",
              "This measure word for some replaces the individual measure: those umbrellas.",
              "But after a number, always use the noun's own measure word: two chickens.")
    s.word("嗰啲", "It means those, or that, for things you don't count one by one.")
    s.build("畀 嗰 啲 橙 我 啦 。", "Give me those oranges.")
    s.build("畀 嗰 啲 我 啦 。", "Give me those.")
    s.word("包", "It means a pack, or packet.")
    s.word("煙仔", "It means a cigarette.")
    s.build("啲 煙仔 個 二 銀錢=w:銀錢:ngan4-cin2 包 。", "The cigarettes are $1.20 a pack.")
    s.explain("For $1.10 to $1.90 the 一 is left out: 個二銀錢 = $1.20, 個一 = $1.10.",
              "From one dollar ten to one dollar ninety, leave out the word one: the dollar measure, then two, is one dollar twenty.")
    s.listen("畀 嗰 啲 我 啦 。", "Give me those.")
    s.explain(*ROLE)
    s.say("Say you would like to buy some beef.", "我 想 買 啲 牛肉 。", "I'd like to buy some beef.")
    s.say("Say he also wants to buy some beef.", "佢 都 想 買 啲 牛肉 。", "He also wants to buy some beef.")
    s.say("Say you would like to buy a pack of cigarettes.", "我 想 買 包 煙仔 。", "I'd like to buy a pack of cigarettes.")
    s.say("Say you would like to buy a chicken.", "我 想 買 隻 雞 。", "I'd like to buy a chicken.")
    s.say("Ask how much these chickens are per catty.", "呢 啲 雞 幾多 錢 斤 呀 ？", "How much are these chickens per catty?")
    s.character("魚")
    s.character("雞")
    out.append(s)

    # ---- Session 4: cloth and books; money measures (Notes 5-6; Drills 1.4-1.5, 4, 6, 15) ----------
    s = Session(c, 7, 4, "By the yard, by the book",
                "Price things per yard and per book, and say amounts like $12.40.",
                ["Say 'per yard', 'for two yards' and 'each'.", "Read a price with dollars and dimes."],
                ["A standard measure after a price means 'per': 九蚊碼. An individual measure means 'each': 十蚊本.",
                 "個 for dollars with dimes: 十二個四 = $12.40."])
    s.explain("Cloth by the yard, books by the copy, and prices with dimes.",
              "Cloth by the yard, books by the copy, and prices with dollars and dimes.")
    s.explain(*WORDS_FIRST)
    s.word("布", "It means cloth, or fabric.")
    s.word("碼", "It means a yard, in length.")
    s.build("啲 布 幾多 錢 碼 呀 ？", "How much is the cloth per yard?")
    s.build("呢 啲 布 廿 九 蚊 兩 碼 。", "This cloth is $29 for two yards.")
    s.word("書", "It means a book.")
    s.word("本", "It is the measure word for books.")
    s.build("呢 本 書 點=w:點:how 賣 呀 ？", "How much is this book?")
    s.build("呢 兩 本 書 賣 二 十 蚊 本 。", "These two books are $20 each.")
    s.explain("After a price, a standard measure means 'per' (九蚊碼 '$9 a yard'), an individual measure means "
              "'each' (二十蚊本 '$20 each'), and a number + measure means 'for that many' (廿九蚊兩碼 '$29 for two yards').",
              "After a price, a unit like yard means per yard. The measure for books means each.",
              "And a number with a measure means for that many: twenty nine dollars for two yards.")
    s.explain("Dollars with dimes: 十二個四 = $12.40, 十三個六 = $13.60, 十三個半 = $13.50.",
              "Dollars with dimes: twelve, the dollar measure, four, is twelve dollars forty.")
    s.build("呢 件 恤衫 賣 十 二 個 四 。", "This shirt sells for $12.40.")
    s.build("呢 件 恤衫 賣 十 三 個 半 。", "This shirt sells for $13.50.")
    s.listen("呢 本 書 點=w:點:how 賣 呀 ？", "How much is this book?")
    s.explain(*ROLE)
    s.say("Say this shirt sells for twelve dollars twenty.", "呢 件 恤衫 賣 十 二 個 二 。", "This shirt sells for $12.20.")
    s.say("Say this shirt sells for fifteen dollars ninety.", "呢 件 恤衫 賣 十 五 個 九 。", "This shirt sells for $15.90.")
    s.say("Ask how much this cloth is for two yards.", "呢 啲 布 幾多 錢 兩 碼 呀 ？", "How much is this cloth for two yards?")
    s.say("Say these two books are twenty dollars.", "呢 兩 本 書 賣 二 十 蚊 。", "These two books are $20.")
    s.character("書")
    s.character("本")
    out.append(s)

    # ---- Session 5: do you want some? enough? (Drills 8, 9, 11, 12) -------------------------
    s = Session(c, 7, 5, "Is five pounds enough?",
                "Answer 'do you want some?', say whether an amount is enough, and ask for a number of things.",
                ["Answer yes and ask for two.", "Say 'not enough, I want six'."],
                ["愛唔愛…? 'do you want…?'", "畀 + amount + 呢啲 + 我 'give me (amount) of these'."])
    s.explain("Do you want some, and is it enough?", "Do you want some, and is it enough?")
    s.review("夠")
    s.build("你 愛 唔 愛 煙仔 呀 ？", "Do you want cigarettes?")
    s.build("愛 ， 畀 兩 包 我 啦 。", "Yes, give me two packs please.")
    s.build("你 愛 唔 愛 啤酒 呀 ？", "Do you want beer?")
    s.build("愛 ， 畀 兩 枝 我 啦 。", "Yes, give me two bottles please.")
    s.build("五 磅 夠 唔 夠 呀 ？", "Is five pounds enough?")
    s.build("夠 嘞 。", "That's enough.")
    s.build("唔 夠 ， 我 愛 六 磅 。", "No, I want six pounds.")
    s.build("呢 啲 係 糖 。 畀 三 磅 我 啦 。", "This is sugar. Give me three pounds.")
    s.build("畀 三 磅 呢 啲 我 啦 。", "Give me three pounds of this.")
    s.build("唔該 你 畀 本 我 啦 。", "Please give me one (book).")
    s.explain("畀三磅呢啲我啦 'give me three pounds of this': the amount comes before 呢啲. "
              "唔該你畀本我啦 'please give me one': the measure alone means one.",
              "Give me three pounds of this: the amount comes before the word for this.",
              "Please give me one: the measure word alone means one.")
    s.listen("五 磅 夠 唔 夠 呀 ？", "Is five pounds enough?")
    s.explain(*ROLE)
    s.say("Ask if three catties are enough.", "三 斤 夠 唔 夠 呀 ？", "Are three catties enough?")
    s.say("Say no, you want seven catties.", "唔 夠 ， 我 愛 七 斤 。", "No, I want seven catties.")
    s.say("Ask if one chicken is enough.", "一 隻 雞 夠 唔 夠 呀 ？", "Is one chicken enough?")
    s.say("Say no, you want two.", "唔 夠 ， 我 愛 兩 隻 。", "No, I want two.")
    s.say("Say these are pencils, and ask for four.", "呢 啲 係 鉛筆 。 畀 四 枝 我 啦 。",
          "These are pencils. Give me four.")
    s.say("Say these are apples, and ask for six of them.", "畀 六 個 呢 啲 我 啦 。", "Give me six of these.")
    s.character("愛")
    out.append(s)

    # ---- Session 6: what in the world is this? (Note 4; Drill 14) ----------------------------
    s = Session(c, 7, 6, "What in the world is this?",
                "Ask what something is with 係…嚟㗎, answer with 係…嚟嘅, and ask how many.",
                ["Ask 'what is this?' and 'who is that?'.", "Answer 'it's a pencil' and say how many."],
                ["係…嚟㗎? stresses the noun: 'what in the world is it?'", "Answer with 係…嚟嘅."])
    s.explain("A question-and-answer game: what is this, and how many are there?",
              "A question and answer game: what is this, and how many are there?")
    s.word("嚟嘅", "It goes after a noun in the answer: it is a pencil.")
    s.build("呢 枝 係 咩嘢 嚟㗎 ？", "What's this?")
    s.build("呢 枝 係 鉛筆 嚟嘅 。", "It's a pencil.")
    s.build("嗰 個 係 邊個 嚟㗎 ？", "Who in the world is that?")
    s.explain("係…嚟㗎? stresses what is enclosed: 呢啲係咩嘢嚟㗎? 'what (in the world) is this?' "
              "The answer can use 係…嚟嘅: 呢枝係鉛筆嚟嘅 'it's a pencil'. 呢啲 works for one thing or many.",
              "Is, with this particle at the end, stresses the noun: what in the world is this?",
              "The answer uses the matching ending: it is a pencil.")
    s.build("鉛筆 。 嗰 啲 係 鉛筆 。", "A pencil. Those are pencils.")
    s.build("幾多 枝 呢|ne1 ？", "How many?")
    s.build("四 枝 。", "Four.")
    s.listen("呢 枝 係 鉛筆 嚟嘅 。", "It's a pencil.")
    s.explain(*ROLE)
    s.say("Point at some apples and ask what they are.", "呢 啲 係 咩嘢 嚟㗎 ？", "What's this?")
    s.say("Answer: apples. Those are apples.", "蘋果 。 嗰 啲 係 蘋果 。", "Apples. Those are apples.")
    s.say("Ask how many.", "幾多 個 呢|ne1 ？", "How many?")
    s.say("Answer: three.", "三 個 。", "Three.")
    s.say("Point at a book and ask what it is.", "嗰 本 係 咩嘢 嚟㗎 ？", "What's that?")
    s.say("Answer: it is a book.", "嗰 本 係 書 嚟嘅 。", "It's a book.")
    s.character("鉛筆")
    out.append(s)

    # ---- Session 7: at the grocery (Drills 10, 16; Say It in Cantonese) -----------------------
    s = Session(c, 7, 7, "Shopping for the week",
                "Run whole grocery conversations: what you want, the price per unit, and how many.",
                ["Ask what something sells for and say how many you want.",
                 "Ask 'aren't they…?' with 係唔係."],
                ["點賣? and 幾多錢…? both ask the price.", "係唔係 checks a price: 係唔係八毫子斤呀?"])
    s.explain("Putting it together: whole conversations at the grocery.",
              "Putting it all together: whole conversations at the grocery.")
    s.review("牛奶")
    s.build("啲 牛奶 個 八 銀錢=w:銀錢:ngan4-cin2 枝 。", "The milk is $1.80 a bottle.")
    s.build("啲 蕉 五 毫子 斤 。", "The bananas are 50 cents a catty.")
    s.build("啲 蕉 係 唔係 賣 五 毫子 斤 呀 ？", "Do the bananas sell for 50 cents a catty?")
    s.build("啲 煙仔 點=w:點:how 賣 呀 ？", "What do these cigarettes sell for?")
    s.build("個 二 銀錢=w:銀錢:ngan4-cin2 包 。 你 買 幾多 包 呀 ？", "$1.20 a pack. How many packs do you want?")
    s.build("一 包 夠 嘞 。", "One pack is enough.")
    s.listen("啲 煙仔 點=w:點:how 賣 呀 ？", "What do these cigarettes sell for?")
    s.word("同", "It means and, between two nouns: pork and milk.")
    s.build("豬肉 同 牛奶", "pork and milk")
    s.explain("Say it in Cantonese (FSI section V). First the clerk asks and the customer answers; "
              "then the customer asks and the clerk answers.",
              "Say it in Cantonese. First the clerk asks and the customer answers. Then the other way round.")
    s.say("As the clerk, ask what she wants to buy.", "你 想 買 咩嘢 呀 ？", "What do you want to buy?")
    s.say("As the customer, say you want some beef, and also some pork and milk.",
          "我 想 買 啲 牛肉 ， 都 想 買 啲 豬肉 同 牛奶 。", "I want some beef, and also some pork and milk.")
    s.say("As the clerk, ask if five pounds of sugar is enough.", "五 磅 糖 夠 唔 夠 呀 ？", "Is five pounds of sugar enough?")
    s.say("As the customer, say no, give me ten pounds.", "唔 夠 ， 畀 十 磅 我 啦 。", "Not enough. Give me ten pounds.")
    s.say("As the customer, ask how much the beef sells for.", "啲 牛肉 點=w:點:how 賣 呀 ？", "How much does the beef sell for?")
    s.say("As the clerk, say five dollars eighty a catty.", "五 個 八 銀錢=w:銀錢:ngan4-cin2 斤 。", "$5.80 a catty.")
    s.say("As the customer, ask if this fish is three dollars a catty.", "呢 啲 魚 係 唔係 三 蚊 斤 呀 ？",
          "Is this fish $3 a catty?")
    s.say("As the clerk, say no, this is two eighty; those are three dollars.",
          "唔係 ， 呢 啲 兩 個 八 ， 嗰 啲 三 蚊 斤 。", "No, this is $2.80; those are $3 a catty.")
    s.say("As the customer, ask how much the sugar is per pound.", "啲 糖 幾多 錢 磅 呀 ？", "How much is the sugar per pound?")
    s.say("As the clerk, say seventy five cents a pound.", "七 毫 半 磅 。", "75 cents a pound.")
    s.character("買")
    out.append(s)
    return out
