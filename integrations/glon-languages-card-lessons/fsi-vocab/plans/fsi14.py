"""FSI Cantonese Basic Course, Volume 1 (1970), Lesson 14: lunch in a Chinese restaurant (pp. 309-329).

A Hong Kong native and a foreign friend have lunch: the menu, ordering, roast
suckling pig, shrimp or fish, soup, more beer, the bill. The grammar is the
directional compounds 拎嚟/拎去, verb + 過 'have ever…', 未 'not yet', 一次都
未… 'not even once', A 定係 B 'A or B?', 重 'also, still', 多 + number +
measure 'more', verb + 多啲 'more', 嗎? questions, and 唔好…咁… 'don't … so…'.
Source sections: Basic Conversation, Notes A1-3 and B1-11, Drills 1-15, Say It in Cantonese.
"""
CHAPTER = 14
UNIT = {
    "mainUnitId": "main-1", "number": 14, "title": "FSI 14 — Lunch in a Chinese restaurant",
    "level": "foundation", "sourceCourse": "FSI Cantonese Basic Course, Volume 1 (1970)",
    "sourceLessonNumber": 14, "sourcePages": "309-329",
    "description": ("Vocabulary-first conversion of FSI Lesson 14: asking for the menu, ordering, saying what you "
                    "have and haven't tried, choosing between dishes, asking for more, and paying. Covers the "
                    "Basic Conversation, Notes, Drills 1-15 and Say It in Cantonese."),
}

WORDS = {
    "菜牌": ("coi3 paai2", "menu", "noun", "FSI choipáai."),
    "拎": ("ling1", "carry; take", "verb"),
    "拎嚟": ("ling1 lai4", "bring (here)", "verb"),
    "睇吓": ("tai2 haa5", "have a look", "verb"),
    "外國人": ("ngoi6 gwok3 jan4", "foreigner", "noun"),
    "點菜": ("dim2 coi3", "order food (from a list)", "verb"),
    "介紹": ("gaai3 siu6", "recommend; introduce", "verb"),
    "乳豬": ("jyu5 zyu1", "roast suckling pig", "noun"),
    "一次": ("jat1 ci3", "once; one time", "phrase"),
    "都": ("dou1", "even (with a negative); all; also", "adverb"),
    "試": ("si3", "try", "verb"),
    "嗎": ("maa3", "particle: makes a question (…OK?)", "particle"),
    "蝦": ("haa1", "shrimp; prawn", "noun"),
    "定係": ("ding6 hai6", "or? (in a question: A or B?)", "conjunction",
             "FSI yìhwaahk (抑或); this course uses 定係, the everyday form, which has a recording."),
    "呢|ne1": ("ne1", "particle: and…? (softens a question)", "particle"),
    "隨便": ("ceoi4 bin2", "as you like; either one", "phrase", "FSI sihdaahn (隨但) lā; modern 隨便."),
    "不過": ("bat1 gwo3", "but; however", "conjunction"),
    "都係": ("dou1 hai6", "really; after all (softens a statement)", "adverb", "FSI dōuhaih."),
    "重|zung6": ("zung6", "also; still; in addition", "adverb",
                "FSI juhng. The shared lexicon has 重 cung5 'heavy'."),
    "重": ("zung6", "also; still; in addition", "adverb"),
    "湯": ("tong1", "soup", "noun"),
    "多": ("do1", "more; another (before a number and measure)", "adjective"),
    "真係": ("zan1 hai6", "really; truly", "adverb"),
    "唔錯": ("m4 co3", "good; not bad", "phrase"),
    "多啲": ("do1 di1", "more (after a verb)", "phrase"),
    "多謝晒": ("do1 ze6 saai3", "thank you very much", "phrase"),
    "埋單": ("maai4 daan1", "the bill, please!", "phrase"),
    "碗": ("wun2", "bowl; a bowl of", "classifier"),
    "杯": ("bui1", "cup; a cup or glass of", "classifier"),
    "白飯": ("baak6 faan6", "plain rice", "noun"),
    "炒飯": ("caau2 faan6", "fried rice", "noun"),
    "炒麵": ("caau2 min6", "fried noodles", "noun"),
    "湯麵": ("tong1 min6", "noodle soup", "noun"),
    "匙羹": ("ci4 gang1", "spoon", "noun"),
    "筷子": ("faai3 zi2", "chopsticks", "noun", "FSI faaijí."),
    "中菜": ("zung1 coi3", "Chinese food", "noun"),
    "西餐": ("sai1 caan1", "Western food; a Western meal", "noun"),
    "上海菜": ("soeng6 hoi2 coi3", "Shanghai food", "noun"),
    "廣東菜": ("gwong2 dung1 coi3", "Cantonese food", "noun"),
    "日本菜": ("jat6 bun2 coi3", "Japanese food", "noun"),
    "樣": ("joeng6", "kind; sort", "classifier"),
    "酒家": ("zau2 gaa1", "Chinese restaurant", "noun"),
    "次": ("ci3", "time (occasion)", "classifier"),
}

WORDS_FIRST = ("New words first: listen, repeat, then say each word from its meaning.",
               "First the new words. Listen and repeat, then say each word from its meaning.")
ROLE = ("Role-play. Say each turn aloud in Cantonese, then reveal the answer to check.",)


def sessions(c, Session):
    out = []

    # ---- Session 1: bring me a menu (BC 1-6; Notes A3, B1) -------------------------------------------
    s = Session(c, 14, 1, "Bring me a menu",
                "Call the waiter, ask for the menu, and ask a friend to recommend something.",
                ["Say 'waiter! please bring me a menu to look at'.", "Say 'I don't know how to order; please recommend something'."],
                ["拎 + thing + 嚟 'bring it here'.", "Verb + 吓: have a quick go: 睇吓, 介紹吓."])
    s.explain("FSI Lesson 14. A Hong Kong native and a foreign friend have lunch in a Chinese restaurant.",
              "Lesson fourteen. A Hong Kong native and a foreign friend have lunch in a Chinese restaurant.")
    s.explain(*WORDS_FIRST)
    s.review("伙記")
    s.build("呀 ， 伙記 ！", "Waiter!")
    s.word("菜牌", "It means a menu.")
    s.word("拎", "It means carry, or take.")
    s.word("拎嚟", "It means bring here.")
    s.word("睇吓", "It means have a look.")
    s.build("唔該 你 拎 個 菜牌 嚟 畀 我 睇吓 啦 。", "Please bring me a menu to have a look at.")
    s.build("好 呀 ， 就 嚟 。", "Yes sir: coming right away.")
    s.word("外國人", "It means a foreigner.")
    s.word("點菜", "It means order food.")
    s.build("我 唔 識 點菜 㗎 。", "I don't know how to order food.")
    s.word("介紹", "It means recommend, or introduce.")
    s.build("唔該 你 介紹 吓 啦 。", "Please make a recommendation.")
    s.build("咁|gam2 ， 等 我 點 啦 。", "Well then, I'll choose.")
    s.explain("拎…嚟 'bring here', 拎…去 'take there': the thing goes in the middle: 拎個菜牌嚟. "
              "Verb + 吓 is a quick, casual go: 睇吓 'have a look', 介紹吓 'make a suggestion'.",
              "Carry, a thing, come: bring it here. The thing goes in the middle.",
              "A verb plus this ending means a quick go: have a look, make a suggestion.")
    s.listen("唔該 你 拎 個 菜牌 嚟 畀 我 睇吓 啦 。", "Please bring me a menu to have a look at.")
    s.explain(*ROLE)
    s.say("You are the local. Call the waiter, and ask for a menu.", "伙記 ！ 唔該 你 拎 個 菜牌 嚟 畀 我 睇吓 啦 。",
          "Waiter! Please bring me a menu to have a look at.")
    s.say("You are the waiter. Say: coming right away.", "好 呀 ， 就 嚟 。", "Yes sir: coming right away.")
    s.say("You are the foreigner. Say you don't know how to order: please recommend something.",
          "我 唔 識 點菜 㗎 。 唔該 你 介紹 吓 啦 。", "I don't know how to order food. Please make a recommendation.")
    s.say("As the local, say: well then, I'll choose.", "咁|gam2 ， 等 我 點 啦 。", "Well then, I'll choose.")
    s.character("菜牌")
    s.character("拎")
    out.append(s)

    # ---- Session 2: have you ever? (BC 7-11; Notes B2, B3, B7, B8) -------------------------------------
    s = Session(c, 14, 2, "Have you ever tried it?",
                "Ask whether someone has ever done something, say not yet or never, and suggest trying it.",
                ["Ask 'have you ever eaten roast suckling pig?'", "Say 'not yet; not even once' and 'let's try it, OK?'"],
                ["Verb + 過 + …未呀? 'have you ever…?'", "一次都未 + verb + 過 'not even once'."])
    s.explain("The local suggests a famous dish.", "The local suggests a famous dish.")
    s.explain(*WORDS_FIRST)
    s.word("乳豬", "It means roast suckling pig.")
    s.review("過")
    s.explain("過 after a verb means you have had the experience: 食過 'have eaten (it) before'. "
              "…未呀? at the end asks 'yet?': 你食過乳豬未呀? 'have you ever eaten suckling pig?'",
              "Pass, after a verb, means you have done it before: have eaten it before.",
              "Not yet, at the end, asks: have you ever?")
    s.build("你 食 過 乳豬 未 呀 ？", "Have you ever eaten roast suckling pig?")
    s.build("未 呀 。", "Not yet.")
    s.word("一次", "It means once, one time.")
    s.word("都", "With a negative, it means: not even.", new_meaning=True)
    s.build("一次 都 未 食 過 。", "I haven't eaten it even once.")
    s.review("試")
    s.word("嗎", "At the end of a sentence, it makes a question.")
    s.build("試 吓 啦 ， 好 嗎 ？", "Let's try it, OK?")
    s.build("好 呀 。", "Fine.")
    s.explain("嗎 turns a statement into a yes-or-no question: 好嗎? 'OK?' It is not used with questions that are already "
              "questions, such as 好唔好呀? 未 'not yet' means you still might.",
              "This particle turns a statement into a yes or no question.",
              "Not yet means you still might do it.")
    s.listen("你 食 過 乳豬 未 呀 ？", "Have you ever eaten roast suckling pig?")
    s.explain(*ROLE)
    s.say("As the local, ask if he has ever eaten roast suckling pig.", "你 食 過 乳豬 未 呀 ？",
          "Have you ever eaten roast suckling pig?")
    s.say("As the foreigner, say not yet: not even once.", "未 呀 。 一次 都 未 食 過 。",
          "Not yet. I haven't eaten it even once.")
    s.say("As the local, say: let's try it, OK?", "試 吓 啦 ， 好 嗎 ？", "Let's try it, OK?")
    s.say("Ask if he has ever been to America.", "你 去 過 美國 未 呀 ？", "Have you ever been to America?")
    s.say("Say yes, you have.", "去 過 。", "Yes, I have.")
    s.character("試")
    s.character("過")
    out.append(s)

    # ---- Session 3: shrimp or fish? (BC 12-17; Notes B5, B6, B11) --------------------------------------
    s = Session(c, 14, 3, "Shrimp or fish?",
                "Offer a choice, say either one is fine, and gently say which you prefer.",
                ["Ask 'would you like shrimp, or fish?'", "Say 'either one; but I really like shrimp'."],
                ["A 定係 B 呢? 'A or B?'", "不過 'but'; 都係 softens: 'really, after all'."])
    s.explain("Shrimp or fish?", "Shrimp or fish?")
    s.explain(*WORDS_FIRST)
    s.word("蝦", "It means shrimp, or prawn.")
    s.word("定係", "In a question it means or: this, or that?")
    s.review("呢|ne1")
    s.build("你 鍾意 食 蝦 定係 食 魚 呢|ne1 ？", "Do you prefer shrimp, or fish?")
    s.review("隨便")
    s.build("隨便 啦 。", "As you wish: either one.")
    s.word("不過", "It means but, or however.")
    s.word("都係", "It softens what you say: really, after all.")
    s.build("不過 我 都係 鍾意 食 蝦 。", "Although I really like shrimp.")
    s.explain("A 定係 B 呢? asks which one: 你飲茶定係飲咖啡呢? 'tea or coffee?' It can't be answered 'no thanks'. "
              "都係 is said lightly, to soften a preference: 'though I'd rather have shrimp'.",
              "A or B asks which one. It cannot be answered: no thanks.",
              "This word, said lightly, softens a preference.")
    s.build("你 飲 茶 定係 飲 咖啡 呢|ne1 ？", "Would you like tea, or coffee?")
    s.build("魚 同 蝦 都 好 好食 ， 不過 我 都係 鍾意 食 蝦 。",
            "Fish and shrimp are both good, but I really prefer shrimp.")
    s.listen("你 鍾意 食 蝦 定係 食 魚 呢|ne1 ？", "Do you prefer shrimp, or fish?")
    s.explain(*ROLE)
    s.say("As the local, ask if he prefers shrimp or fish.", "你 鍾意 食 蝦 定係 食 魚 呢|ne1 ？",
          "Do you prefer shrimp, or fish?")
    s.say("As the foreigner, say either one: but you really like shrimp.", "隨便 啦 。 不過 我 都係 鍾意 食 蝦 。",
          "Either one. Although I really like shrimp.")
    s.say("Ask if she wants to go to Central or Kowloon.", "你 去 中環 定係 去 九龍 呢|ne1 ？",
          "Are you going to Central or to Kowloon?")
    s.say("Ask if he wants beef or pork.", "你 愛 牛肉 定係 愛 豬肉 呢|ne1 ？", "Do you want beef, or pork?")
    s.character("蝦")
    out.append(s)

    # ---- Session 4: what else? more beer (BC 18-26; Notes B9, B10) --------------------------------------
    s = Session(c, 14, 4, "Two more beers, please",
                "Ask what else to order, ask for more, praise the food, and ask for the bill.",
                ["Say 'let's have a soup too' and 'two more bottles of beer, please'.", "Say 'the suckling pig is really good' and 'the bill, please!'"],
                ["重 before a verb: also, still.", "多 + number + measure: more: 多兩枝啤酒."])
    s.explain("They order more, and pay.", "They order more, and pay.")
    s.explain(*WORDS_FIRST)
    s.word("重|zung6", "Before a verb, it means also, or still.")
    s.review("愛")
    s.build("我哋 重 想 愛 啲 咩嘢 呢|ne1 ？", "What else do we want to have?")
    s.word("湯", "It means soup.")
    s.build("重 想 愛 個 湯 添 。", "In addition, let's have a soup too.")
    s.word("多", "Before a number and measure word, it means more.")
    s.build("伙記 ！ 畀 多 兩 枝 啤酒 我哋 添 啦 。", "Waiter! Please give us two more bottles of beer.")
    s.review("真係")
    s.word("唔錯", "It means good, not bad.")
    s.build("啲 乳豬 真係 唔錯 。", "The suckling pig is really good.")
    s.word("多啲", "After a verb, it means more.")
    s.build("食 多啲 啦 ！", "Have some more!")
    s.word("多謝晒", "It means thank you very much.")
    s.build("夠 嘞 。 多謝晒 。", "I've had plenty. Thanks a lot.")
    s.word("埋單", "It means: the bill, please!")
    s.build("伙記 ！ 埋單 ！", "Waiter! The check, please!")
    s.explain("多 'more' goes before a number and measure word: 多兩枝 'two more bottles', 多枝 'another bottle'. "
              "After a verb, 多啲 means 'more': 食多啲 'eat more'. 重 'also, still' goes before the verb, often with 添 at the end.",
              "More, before a number and measure word: two more bottles. Another bottle.",
              "After a verb, more: eat some more. Also goes before the verb, often with in addition at the end.")
    s.listen("啲 乳豬 真係 唔錯 。", "The suckling pig is really good.")
    s.explain(*ROLE)
    s.say("As the local, ask what else you want to have.", "我哋 重 想 愛 啲 咩嘢 呢|ne1 ？", "What else do we want to have?")
    s.say("Say: let's have a soup too.", "重 想 愛 個 湯 添 。", "Let's have a soup too.")
    s.say("Call the waiter and ask for two more bottles of beer.", "伙記 ！ 畀 多 兩 枝 啤酒 我哋 添 啦 。",
          "Waiter! Please give us two more bottles of beer.")
    s.say("As the foreigner, say the suckling pig is really good.", "啲 乳豬 真係 唔錯 。", "The suckling pig is really good.")
    s.say("As the local, say: have some more!", "食 多啲 啦 ！", "Have some more!")
    s.say("As the foreigner, say you've had plenty, thanks a lot.", "夠 嘞 。 多謝晒 。", "I've had plenty. Thanks a lot.")
    s.say("Call for the bill.", "伙記 ！ 埋單 ！", "Waiter! The check, please!")
    s.character("湯")
    s.character("多")
    out.append(s)

    # ---- Session 5: bowls, cups and chopsticks (Drills 1, 4, 5, 10) --------------------------------------
    s = Session(c, 14, 5, "A bowl of rice",
                "Ask a waiter for bowls, cups, spoons and chopsticks, and for one more of something.",
                ["Say 'please give me another bowl of rice'.", "Say 'bring another pair of chopsticks'."],
                ["碗, 杯: measure words for a bowl of, a cup of.", "拎多 + measure + 嚟 'bring another'."])
    s.explain("At the table: bowls, cups and chopsticks.", "At the table: bowls, cups and chopsticks.")
    s.explain(*WORDS_FIRST)
    s.word("碗", "It means a bowl, or a bowl of.")
    s.build("飲 碗 湯 啦 。", "Please have a bowl of soup.")
    s.build("飲 多 碗 湯 啦 。", "Have another bowl of soup.")
    s.word("杯", "It means a cup, or a cup of.")
    s.build("唔該 你 畀 杯 茶 我 啦 。", "Please give me a cup of tea.")
    s.word("白飯", "It means plain rice.")
    s.build("唔該 你 畀 多 碗 白飯 我 啦 。", "Please give me another bowl of rice.")
    s.word("炒飯", "It means fried rice.")
    s.word("炒麵", "It means fried noodles.")
    s.word("湯麵", "It means noodle soup.")
    s.build("你 鍾意 食 炒麵 定係 湯麵 呢|ne1 ？", "Would you like fried noodles or noodle soup?")
    s.word("匙羹", "It means a spoon.")
    s.word("筷子", "It means chopsticks.")
    s.build("畀 隻 匙羹 我 啦 。", "Please give me a spoon.")
    s.build("唔該 你 畀 多 對 筷子 我 啦 。", "Please give me another pair of chopsticks.")
    s.build("唔該 你 拎 多 兩 隻 杯 嚟 添 。", "Bring two more cups, too.")
    s.explain("碗 and 杯 are measure words: 一碗湯 'a bowl of soup', 一杯茶 'a cup of tea'. Spoons take 隻; "
              "chopsticks come in pairs, 對.",
              "Bowl and cup are measure words: a bowl of soup, a cup of tea.",
              "Spoons take the measure word for single things. Chopsticks come in pairs.")
    s.listen("唔該 你 畀 多 碗 白飯 我 啦 。", "Please give me another bowl of rice.")
    s.explain(*ROLE)
    s.say("Ask the waiter for a bowl of noodle soup.", "唔該 你 畀 碗 湯麵 我 啦 。", "Please give me a bowl of noodle soup.")
    s.say("Ask for another cup of coffee.", "唔該 你 畀 多 杯 咖啡 我 啦 。", "Please give me another cup of coffee.")
    s.say("Ask for a plate of fried rice.", "畀 個 炒飯 我 啦 。", "Give me an order of fried rice.")
    s.say("Ask him to bring another spoon.", "唔該 你 拎 多 隻 匙羹 嚟 。", "Please bring another spoon.")
    s.character("碗")
    s.character("杯")
    out.append(s)

    # ---- Session 6: Chinese or Western? have you ever? (Drills 2, 3, 7-9, 11-13) --------------------------
    s = Session(c, 14, 6, "Chinese or Western food?",
                "Choose between kinds of food, say you like both, and talk about what you have and haven't done.",
                ["Ask 'Chinese food or Western food?' and say 'I like both'.", "Say 'I've never been to this restaurant'."],
                ["兩樣都鍾意 'like both kinds'.", "未 + verb + 過 'never have…'; 一次都未… 'not even once'."])
    s.explain("Kinds of food, and things you have and haven't done.", "Kinds of food, and things you have and haven't done.")
    s.explain(*WORDS_FIRST)
    s.word("中菜", "It means Chinese food.")
    s.word("西餐", "It means Western food.")
    s.word("上海菜", "It means Shanghai food.")
    s.word("廣東菜", "It means Cantonese food.")
    s.word("日本菜", "It means Japanese food.")
    s.build("你 鍾意 中菜 定係 西餐 呢|ne1 ？", "Would you prefer Chinese food, or Western food?")
    s.build("隨便 啦 。 中菜 同 西餐 都 得 。", "Either one. Chinese and Western food are both fine.")
    s.word("樣", "It means a kind, or sort.")
    s.build("我 兩 樣 都 鍾意 。", "I like both kinds.")
    s.word("酒家", "It means a Chinese restaurant.")
    s.build("我 未 嚟 過 呢 間 酒家 。", "I've never been to this restaurant.")
    s.build("我 未 揸 過 車 。", "I've never driven a car.")
    s.build("你 食 晒 啲 蝦 未 呀 ？", "Have you eaten up all the shrimp?")
    s.build("食 晒 嘞 ， 我 重 想 愛 啲 添 。", "I've eaten them all, and I want some more.")
    s.review("次")
    s.build("你 去 過 幾多 次 呀 ？", "How many times have you been there?")
    s.build("一次 都 未 去 過 。", "I've never been even once.")
    s.explain("未 + verb + 過 'have never…': 我未嚟過 'I've never been here'. 晒 + 未呀? 'all … yet?' "
              "一次都未去過 'not been even once'.",
              "Not yet, a verb, and the experience ending: have never done it.",
              "Not even once: one time, even, not yet, gone.")
    s.listen("你 鍾意 中菜 定係 西餐 呢|ne1 ？", "Would you prefer Chinese food, or Western food?")
    s.explain(*ROLE)
    s.say("Ask if she prefers Shanghai food or Cantonese food.", "你 鍾意 上海菜 定係 廣東菜 呢|ne1 ？",
          "Would you prefer Shanghai food or Cantonese food?")
    s.say("Say you like both.", "我 兩 樣 都 鍾意 。", "I like both kinds.")
    s.say("Ask if he has ever used chopsticks.", "你 用 過 筷子 未 呀 ？", "Have you ever used chopsticks?")
    s.say("Say not yet.", "未 。", "Not yet.")
    s.say("Ask if he has eaten Japanese food before.", "你 食 過 日本菜 未 呀 ？", "Have you eaten Japanese food before?")
    s.character("中菜")
    out.append(s)

    # ---- Session 7: don't eat so much! Say It in Cantonese (Drills 14, 15; Say It) -----------------------
    s = Session(c, 14, 7, "At the table",
                "Tell someone not to overdo it, say you don't even have one, and run a whole meal.",
                ["Say 'don't eat so much!' and 'don't drive so fast!'", "Say 'he has two cars, but I don't even have one'."],
                ["唔好 + verb + 咁 + adjective 'don't … so…'.", "一 + measure + 都冇 'not even one'."])
    s.explain("Not so much, not even one, and a whole meal.", "Not so much, not even one, and a whole meal.")
    s.build("唔好 食 咁 多 呀 。", "Don't eat so much.")
    s.build("唔好 揸 咁 快 呀 。", "Don't drive so fast.")
    s.build("佢 有 兩 架 車 ， 但係 我 一 架 都 冇 。", "He has two cars, but I don't even have one.")
    s.explain("唔好 + verb + 咁 + adjective: 'don't … so …': 唔好飲咁多 'don't drink so much'. "
              "一 + measure + 都冇 'not even one'.",
              "Don't, a verb, so, and an adjective: don't eat so much.",
              "One, a measure word, even, not have: not even one.")
    s.listen("唔好 食 咁 多 呀 。", "Don't eat so much.")
    s.explain("Say it in Cantonese (FSI section V). You speak to the classmate sitting next to you.",
              "Say it in Cantonese. You speak to the classmate sitting next to you, and they answer.")
    s.say("Ask if they have eaten fried noodles before.", "你 食 過 炒麵 未 呀 ？", "Have you eaten fried noodles before?")
    s.say("They say yes, many times.", "食 過 好多 次 。", "Yes, many times.")
    s.say("Ask which they like better, fried noodles or fried rice.", "你 鍾意 食 炒麵 定係 炒飯 呢|ne1 ？",
          "Which do you like better, fried noodles or fried rice?")
    s.say("They say fried rice.", "炒飯 。", "Fried rice.")
    s.say("Say you don't know how to order: would they suggest something?", "我 唔 識 點菜 ， 你 介紹 吓 啦 。",
          "I don't know how to order. Would you suggest something?")
    s.say("They say: let's have fried noodles and a soup, OK?", "食 炒麵 同 飲 個 湯 ， 好 嗎 ？",
          "Let's have fried noodles and a soup, OK?")
    s.say("Ask the waiter to bring two bottles of beer.", "伙記 ， 唔該 你 拎 兩 枝 啤酒 嚟 啦 。",
          "Waiter, would you please bring two bottles of beer?")
    s.say("Ask if they can use chopsticks.", "你 識 唔 識 用 筷子 呀 ？", "Can you use chopsticks?")
    s.say("Say the noodle soup is not bad!", "啲 湯麵 唔錯 ！", "The soup noodles are not bad!")
    s.say("Ask if they have ever eaten roast suckling pig.", "你 食 過 乳豬 未 呀 ？", "Have you ever eaten roast suckling pig?")
    s.say("Say Mr Chan has ten sons.", "陳 先生 有 十 個 仔 。", "Mr Chan has ten sons.")
    s.say("They say: is that so! I don't even have one.", "係 咩 ！ 我 一 個 都 冇 。", "Is that so! I don't even have one.")
    s.say("Say: don't drink so much!", "唔好 飲 咁 多 呀 ！", "Don't drink so much!")
    s.character("筷子")
    out.append(s)
    return out
