"""FSI Cantonese Basic Course, Volume 2 (1970), Lesson 22: how well you do it (Vol. 2 pp. 146-169).

Miss Jones, a young foreign secretary in Hong Kong, talks with Miss Lee, a Cantonese
colleague: her Cantonese, learning to write characters, compliments and modest
replies. The grammar is manner: verb + 得 + adjective (講得好好, 寫得好差),
with an object repeated (寫字寫得好清楚), negatives and questions on the adjective
(寫得唔係幾清楚, 寫得清唔清楚?), 好 + adjective + verb (好勤力讀書), comparing
how people do things (講得好過我, 寫得冇佢咁靚), 太 'too', and 開始 'begin'.
Source sections: Basic Conversation, Notes A and B1-4, Drills 1-18, Say It in Cantonese.
"""
CHAPTER = 22
UNIT = {
    "mainUnitId": "main-1", "number": 22, "title": "FSI 22 — How well you do it",
    "level": "intermediate", "sourceCourse": "FSI Cantonese Basic Course, Volume 2 (1970)",
    "sourceLessonNumber": 22, "sourcePages": "146-169",
    "description": ("Vocabulary-first conversion of FSI Lesson 22: saying how well, how fast or how carefully something "
                    "is done, compliments and modest replies, brothers and sisters, and comparing how people do things. "
                    "Covers the Basic Conversation, Notes, Drills and Say It in Cantonese."),
}

WORDS = {
    "游": ("jau4", "swim", "verb"),
    "唔得": ("m4 dak1", "no good; won't do", "phrase"),
    "得|dak1": ("dak1", "after a verb: in such a way (how it is done)", "particle", "FSI -dāk (manner)."),
    "過獎": ("gwo3 zoeng2", "you praise me too much", "phrase", "FSI gwojéung."),
    "麻麻地": ("maa4 maa2 dei2", "so-so; just scraping by", "phrase", "FSI màhmádéi."),
    "論盡": ("leon6 zeon6", "clumsy; awkward", "adjective", "FSI leuhnjeuhn."),
    "傾偈": ("king1 gai2", "have a chat", "verb", "FSI kīnggái; the shared lexicon has king1 gai1. Tutor to confirm."),
    "啱啱": ("ngaam1 ngaam1", "just now; only a moment ago", "adverb"),
    "開始": ("hoi1 ci2", "begin", "verb", "FSI héisáu (起手) and hōichí."),
    "寫字": ("se2 zi6", "write (characters)", "verb"),
    "第一次": ("dai6 jat1 ci3", "the first time", "phrase"),
    "差": ("caa1", "poor; bad", "adjective", "FSI yáih (曳 jai5) 'awful'; this course uses 差. Tutor to advise which to teach."),
    "太": ("taai3", "too; excessively", "adverb"),
    "謙虛": ("him1 heoi1", "modest", "adjective", "FSI him (謙)."),
    "流利": ("lau4 lei6", "fluent", "adjective"),
    "準": ("zeon2", "accurate; on time", "adjective"),
    "廁所": ("ci3 so2", "toilet", "noun"),
    "漏": ("lau6", "leak", "verb"),
    "緊要": ("gan2 jiu3", "serious; important", "adjective"),
    "水喉": ("seoi2 hau4", "water pipe; tap", "noun"),
    "小心": ("siu2 sam1", "careful", "adjective"),
    "懶": ("laan5", "lazy", "adjective"),
    "勤力": ("kan4 lik6", "hard-working; industrious", "adjective"),
    "細聲": ("sai3 seng1", "quiet-voiced; softly", "adjective"),
}

WORDS_FIRST = ("New words first: listen, repeat, then say each word from its meaning.",
               "First the new words. Listen and repeat, then say each word from its meaning.")
ROLE = ("Role-play. Say each turn aloud in Cantonese, then reveal the answer to check.",)
DAK = "得|dak1"


def sessions(c, Session):
    out = []

    # ---- Session 1: your Cantonese is pretty good (BC 1-5) -------------------------------------------------------------
    s = Session(c, 22, 1, "Your Cantonese is pretty good",
                "Pay a compliment, reply modestly, and say you've just begun something.",
                ["Say 'your Cantonese is pretty good now' and reply 'you praise me too much'.",
                 "Say 'the first time I talked with you, you had just begun to learn characters'."],
                ["Verb + 得 + adjective: how it is done.", "啱啱開始 'just begun'."])
    s.explain("FSI Lesson 22. Miss Jones, a young foreign secretary in Hong Kong, talks with Miss Lee, who works in the same office.",
              "Lesson twenty-two. Miss Jones, a young foreign secretary in Hong Kong, talks with Miss Lee, who works in the same office.")
    s.explain(*WORDS_FIRST)
    s.word(DAK, "After a verb, before an adjective, it tells how it is done.", new_meaning=True)
    s.build("你 嘅 廣東話 而家 講 " + DAK + " 幾 好 噃 。", "Say! Your Cantonese is pretty good now.")
    s.word("過獎", "It means: you praise me too much.")
    s.word("麻麻地", "It means so-so.")
    s.build("過獎 嘞 ， 麻麻地 啫 。", "You overdo it: it just barely scrapes by.")
    s.word("論盡", "It means clumsy.")
    s.build("我 講 " + DAK + " 好 論盡 㗎 。", "I speak very clumsily.")
    s.word("第一次", "It means the first time.")
    s.word("傾偈", "It means have a chat.")
    s.word("啱啱", "It means just now.")
    s.word("開始", "It means begin.")
    s.word("寫字", "It means write characters.")
    s.build("我 第一次 同 你 傾偈 ， 你 啱啱 開始 學 寫字 ， 係 唔 係 呢|ne1 ？",
            "The first time I talked with you, you had just begun to learn Chinese characters, isn't that right?")
    s.build("係 。 我 同 我 細佬 兩 個 一齊 學 。", "That's right. My younger brother and I are studying together.")
    s.explain("Verb + 得 + adjective says how something is done: 講得好 'speaks well', 講得好論盡 'speaks very clumsily'. "
              "過獎 'you praise me too much' is the usual reply to a compliment.",
              "A verb, this particle, and an adjective, say how something is done: speaks well, speaks clumsily.",
              "You praise me too much, is the usual reply to a compliment.")
    s.listen("你 嘅 廣東話 而家 講 " + DAK + " 幾 好 噃 。", "Say! Your Cantonese is pretty good now.")
    s.explain(*ROLE)
    s.say("You are Miss Jones. Tell Miss Lee her Cantonese is pretty good now.", "你 嘅 廣東話 而家 講 " + DAK + " 幾 好 噃 。",
          "Your Cantonese is pretty good now.")
    s.say("You are Miss Lee. Say you praise me too much: it's so-so; I speak very clumsily.",
          "過獎 嘞 ， 麻麻地 啫 。 我 講 " + DAK + " 好 論盡 㗎 。", "You praise me too much: it's so-so. I speak very clumsily.")
    s.say("As Miss Jones, say the first time you chatted, she had just begun to learn characters.",
          "我 第一次 同 你 傾偈 ， 你 啱啱 開始 學 寫字 ， 係 唔 係 呢|ne1 ？",
          "The first time I talked with you, you had just begun to learn characters, isn't that right?")
    s.say("As Miss Lee, say yes: you and your younger brother are studying together.", "係 。 我 同 我 細佬 兩 個 一齊 學 。",
          "That's right. My younger brother and I are studying together.")
    s.character("開始")
    out.append(s)

    # ---- Session 2: my writing is awful (BC 6-11) ------------------------------------------------------------------------
    s = Session(c, 22, 2, "My writing is awful",
                "Ask how someone is doing, say how well people write, and compare.",
                ["Ask 'how are you doing?' and answer 'my writing is awful'.",
                 "Say 'my brother writes well, but I don't write as well as he does'."],
                ["Verb + 得 + 點呀? 'how is it going?'", "Verb + 得 + 冇 + B + 咁 + adjective."])
    s.explain("How is the writing going?", "How is the writing going?")
    s.explain(*WORDS_FIRST)
    s.build("學 " + DAK + " 點 呀 ？", "How are you doing?")
    s.word("差", "It means poor, or bad.")
    s.build("寫 " + DAK + " 好 差 。", "My writing is awful.")
    s.build("我 細佬 寫 " + DAK + " 唔錯 ， 但係 我 寫 " + DAK + " 冇 佢 咁 靚 。",
            "My younger brother writes pretty well, but I don't write as well as he.")
    s.build("呢 啲 字 係 唔 係 你 寫 㗎 ？", "These characters: are they ones you wrote?")
    s.build("冇錯 。", "That's right.")
    s.build("寫 " + DAK + " 唔錯 呀 。 學 " + DAK + " 幾 快 噃 。", "They're written quite well. You learn fast!")
    s.build("先生 好 啫 。", "It's just that the teacher is good.")
    s.explain("點呀? after verb + 得 asks how it's going: 學得點呀? 'how is your learning going?' To compare how two people do "
              "something: 我寫得冇佢咁靚 'I don't write as nicely as he does'.",
              "How, after a verb and this particle, asks how it is going.",
              "To compare: I write not as nicely as he does.")
    s.listen("寫 " + DAK + " 唔錯 呀 。 學 " + DAK + " 幾 快 噃 。", "They're written quite well. You learn fast!")
    s.explain(*ROLE)
    s.say("As Miss Jones, ask how she's doing.", "學 " + DAK + " 點 呀 ？", "How are you doing?")
    s.say("As Miss Lee, say your writing is awful: your brother writes well, but you don't write as well.",
          "寫 " + DAK + " 好 差 。 我 細佬 寫 " + DAK + " 唔錯 ， 但係 我 寫 " + DAK + " 冇 佢 咁 靚 。",
          "My writing is awful. My younger brother writes pretty well, but I don't write as well as he.")
    s.say("As Miss Jones, see some characters and ask if she wrote them.", "呢 啲 字 係 唔 係 你 寫 㗎 ？",
          "These characters: are they ones you wrote?")
    s.say("Say they're quite well written: she learns fast!", "寫 " + DAK + " 唔錯 呀 。 學 " + DAK + " 幾 快 噃 。",
          "They're written quite well. You learn fast!")
    s.say("As Miss Lee, say it's just that the teacher is good.", "先生 好 啫 。", "It's just that the teacher is good.")
    s.character("寫字")
    out.append(s)

    # ---- Session 3: you're too modest (BC 12-15; Note B4) ------------------------------------------------------------------
    s = Session(c, 22, 3, "You're too modest",
                "Compliment someone's cooking, ask to learn from them, and answer a modest reply.",
                ["Say 'I hear you cook Chinese food very well; I'd like to learn from you'.", "Say 'you're too modest'."],
                ["跟 + person + 學 'learn from'.", "太 + adjective 'too'."])
    s.explain("Miss Lee returns the compliment.", "Miss Lee returns the compliment.")
    s.explain(*WORDS_FIRST)
    s.review("好食")
    s.build("呀 ， 我 聽講 你 煮 中菜 煮 " + DAK + " 好 好食 。", "Oh, I hear that you cook Chinese food very well.")
    s.review("跟")
    s.build("我 好 想 跟 你 學 吓 。", "I'd like very much to learn from you.")
    s.word("唔得", "It means no good.")
    s.build("你 過獎 啫 ， 我 唔得 嘅 。", "You praise me too much. I'm no good.")
    s.word("太", "It means too.")
    s.word("謙虛", "It means modest.")
    s.build("你 太 謙虛 嘞 。", "You're too modest.")
    s.build("呢 條 裙 長 啲 。", "This skirt is a bit too long.")
    s.explain("With a verb object, repeat the verb before 得: 煮中國菜煮得好好食. 太 + adjective means 'much too': 太謙虛. "
              "Adjective + 啲 means 'a bit too': 長啲 'a bit long'.",
              "With an object, repeat the verb: cook Chinese food, cook it well.",
              "Too, plus an adjective, means much too. An adjective, and a little, means a bit too.")
    s.listen("我 好 想 跟 你 學 吓 。", "I'd like very much to learn from you.")
    s.explain(*ROLE)
    s.say("As Miss Lee, say you hear she cooks Chinese food very well.", "呀 ， 我 聽講 你 煮 中菜 煮 " + DAK + " 好 好食 。",
          "Oh, I hear that you cook Chinese food very well.")
    s.say("Say you'd like very much to learn from her.", "我 好 想 跟 你 學 吓 。", "I'd like very much to learn from you.")
    s.say("As Miss Jones, say you praise me too much: I'm no good.", "你 過獎 啫 ， 我 唔得 嘅 。", "You praise me too much. I'm no good.")
    s.say("As Miss Lee, say she's too modest.", "你 太 謙虛 嘞 。", "You're too modest.")
    s.character("太")
    out.append(s)

    # ---- Session 4: clearly, fast, carefully (Notes B1; Drills 2, 11, 15, 18) -----------------------------------------------
    s = Session(c, 22, 4, "He writes clearly",
                "Say how someone does something, and ask whether they do it well.",
                ["Say 'he writes very clearly' and 'I don't write very clearly'.", "Ask 'do you write clearly?'"],
                ["Verb + 得 + 好 / 唔係幾 + adjective; adjective-唔-adjective?", "好 + adjective + verb: 好勤力讀書."])
    s.explain("How things are done.", "How things are done.")
    s.explain(*WORDS_FIRST)
    s.build("佢 行 " + DAK + " 好 快 。", "He walks very fast.")
    s.review("清楚")
    s.build("佢 寫字 寫 " + DAK + " 好 清楚 。", "He writes very clearly.")
    s.build("我 寫字 寫 " + DAK + " 唔 係 幾 清楚 。", "I don't write clearly.")
    s.build("你 寫字 寫 " + DAK + " 清楚 唔 清楚 呀 ？", "Do you write clearly?")
    s.build("呢 啲 字 寫 " + DAK + " 好 清楚 。", "These words are written very clearly.")
    s.build("佢 揸車 揸 " + DAK + " 好 快 。", "He drives fast.")
    s.build("佢 揸車 好 快 。", "He drives fast.")
    s.word("勤力", "It means hard-working.")
    s.build("佢 好 勤力 讀 書 。", "He studies very hard.")
    s.word("懶", "It means lazy.")
    s.build("我 細佬 好 懶 讀 書 。", "My younger brother is lazy in his studying.")
    s.word("小心", "It means careful.")
    s.build("我 哥哥 揸車 好 小心 。", "My elder brother drives carefully.")
    s.explain("The negative and question go on the adjective: 寫得唔係幾清楚 'doesn't write very clearly', 寫得清唔清楚? "
              "'do you write clearly?' A few adjectives go before the verb instead: 好勤力讀書 'studies hard'.",
              "The negative and the question go on the adjective: write not very clearly; write clearly or not?",
              "A few adjectives go before the verb instead: very hard-working, study.")
    s.listen("你 寫字 寫 " + DAK + " 清楚 唔 清楚 呀 ？", "Do you write clearly?")
    s.explain(*ROLE)
    s.say("Say your elder sister writes very clearly.", "我 家姐 寫字 寫 " + DAK + " 好 清楚 。", "My elder sister writes very clearly.")
    s.say("Say she doesn't write clearly.", "佢 寫字 寫 " + DAK + " 唔 係 幾 清楚 。", "She doesn't write clearly.")
    s.say("Say your younger sister works hard at learning to write.", "我 細妹 好 勤力 學 寫字 。",
          "My younger sister works hard at learning to write.")
    s.say("Say your father drives a car carefully.", "我 爸爸 揸車 好 小心 。", "My father drives a car carefully.")
    s.character("清楚")
    out.append(s)

    # ---- Session 5: better than me (Notes B2; Drills 12-14) ----------------------------------------------------------------
    s = Session(c, 22, 5, "Better than me",
                "Compare how well two people do something.",
                ["Say 'my younger brother speaks Cantonese better than I'.", "Say 'she swims not as well as my elder sister'."],
                ["Verb + 得 + adjective + 過 + B.", "Verb + 得 + 冇 + B + 咁 + adjective; 同 B 一樣."])
    s.explain("Comparing how people do things.", "Comparing how people do things.")
    s.explain(*WORDS_FIRST)
    s.build("我 細佬 講 廣東話 講 " + DAK + " 好 過 我 。", "My younger brother speaks Cantonese better than I.")
    s.word("游", "It means swim.")
    s.build("佢 游水 游 " + DAK + " 冇 我 家姐 咁 好 。", "She swims not as well as my elder sister.")
    s.build("佢 打牌 打 " + DAK + " 快 過 我 。", "He plays mahjong faster than I.")
    s.build("我 打牌 打 " + DAK + " 冇 佢 咁 快 。", "I don't play as fast as he.")
    s.build("佢 寫字 寫 " + DAK + " 同 你 一樣 咁 好 。", "He writes just as well as you.")
    s.word("流利", "It means fluent.")
    s.build("佢 講 英文 講 " + DAK + " 好 流利 。", "He speaks English fluently.")
    s.build("佢 講 " + DAK + " 流利 過 我 。", "She speaks more fluently than I do.")
    s.word("細聲", "It means quiet-voiced, softly.")
    s.review("大聲")
    s.build("佢 講 嘢 講 " + DAK + " 好 細聲 。", "She speaks in a very small voice.")
    s.build("唔該 你 叫 佢 講 大聲 啲 。", "Ask her to speak a little louder.")
    s.explain("Put the comparison after verb + 得: 講得好過我 'speaks better than me', 打得冇佢咁快 'plays not as fast as him', "
              "寫得同你一樣咁好 'writes just as well as you'.",
              "Put the comparison after the verb and this particle: speaks better than me.",
              "Plays, not as fast as him. Writes just as well as you.")
    s.listen("我 細佬 講 廣東話 講 " + DAK + " 好 過 我 。", "My younger brother speaks Cantonese better than I.")
    s.explain(*ROLE)
    s.say("Ask if their elder sister speaks Cantonese fluently.", "你 家姐 講 廣東話 講 " + DAK + " 流利 唔 流利 呀 ？",
          "Does your elder sister speak Cantonese fluently?")
    s.say("They say she speaks more fluently than they do.", "佢 講 " + DAK + " 流利 過 我 。", "She speaks more fluently than I do.")
    s.say("Say he doesn't drive as fast as your younger brother.", "佢 揸車 揸 " + DAK + " 冇 我 細佬 咁 快 。",
          "He doesn't drive as fast as my younger brother.")
    s.say("Say the way you swim is terrible.", "我 游水 游 " + DAK + " 好 差 。", "The way I swim is terrible!")
    s.say("They say not so: you swim pretty well.", "唔 係 ， 你 游 " + DAK + " 幾 好 噃 。", "Not so! You swim pretty well.")
    s.character("流利")
    out.append(s)

    # ---- Session 6: leaks and watches (Drills 2, 3) ------------------------------------------------------------------------
    s = Session(c, 22, 6, "The toilet is leaking",
                "Say how badly something is going, and how well a watch keeps time.",
                ["Say 'the toilet is leaking quite seriously'.", "Ask 'is your watch running on time?'"],
                ["漏得好緊要 'leaking badly'.", "行得準 'keeps good time'."])
    s.explain("Things in the house.", "Things in the house.")
    s.explain(*WORDS_FIRST)
    s.word("廁所", "It means the toilet.")
    s.word("漏", "It means leak.")
    s.word("緊要", "It means serious.")
    s.build("廁所 漏 " + DAK + " 好 緊要 。", "The toilet is leaking quite seriously.")
    s.build("廁所 漏 " + DAK + " 唔 係 幾 緊要 。", "The toilet isn't leaking very badly.")
    s.word("水喉", "It means a water pipe, or tap.")
    s.build("水喉 漏 " + DAK + " 點 呀 ？", "How's the leak in the water pipes?")
    s.build("水喉 漏 " + DAK + " 好 緊要 噃 。", "The pipes are leaking badly.")
    s.word("準", "It means accurate, on time.")
    s.build("你 個 錶 行 " + DAK + " 準 唔 準 呀 ？", "Is your watch running on time?")
    s.build("行 " + DAK + " 好 準 。 而家 四 點 三 個 字 。", "Running right on time: it's now 4:15.")
    s.build("你 識 唔 識 整 呀 ？", "Can you fix it?")
    s.explain("The same pattern works for things: 漏得好緊要 'leaking badly', 行得準 'running on time'. 行 'walk' also means "
              "'run', of a watch.",
              "The same pattern works for things: leaking badly; running on time.",
              "Walk, of a watch, means run.")
    s.listen("廁所 漏 " + DAK + " 好 緊要 。", "The toilet is leaking quite seriously.")
    s.explain(*ROLE)
    s.say("Say the water is leaking pretty badly.", "水喉 漏 " + DAK + " 好 緊要 。", "The water is leaking pretty badly.")
    s.say("They ask if you can fix it.", "你 識 唔 識 整 呀 ？", "Can you fix it?")
    s.say("Ask if their watch is running on time.", "你 個 錶 行 " + DAK + " 準 唔 準 呀 ？", "Is your watch running on time?")
    s.say("Say it's running fast.", "行 " + DAK + " 快 啲 。", "It's running a bit fast.")
    s.character("小心")
    out.append(s)

    # ---- Session 7: Say It in Cantonese ------------------------------------------------------------------------------------
    s = Session(c, 22, 7, "You learn fast",
                "Talk about how well people speak, write and work, and answer compliments.",
                ["Compliment someone's Cantonese and answer modestly.", "Compare how two people do something."],
                ["Verb + 得 + adjective.", "過獎; 太 + adjective."])
    s.explain("Say it in Cantonese (FSI section V). You speak to the person sitting next to you.",
              "Say it in Cantonese. You speak to the person sitting next to you, and they reply.")
    s.say("Say your younger brother speaks Cantonese better than you.", "我 細佬 講 廣東話 講 " + DAK + " 好 過 我 。",
          "My younger brother speaks Cantonese better than I.")
    s.say("They say you're too modest: you speak very well.", "你 太 謙虛 嘞 ， 你 講 " + DAK + " 好 好 。",
          "You're too modest: you speak very well.")
    s.say("Say these characters are not written very clearly.", "呢 啲 字 寫 " + DAK + " 唔 係 幾 清楚 。",
          "These characters are not written very clearly.")
    s.say("They ask who wrote them.", "係 邊個 寫 㗎 ？", "Who was it that wrote them?")
    s.say("Say you hear they cook Chinese food very well.", "我 聽講 你 煮 中菜 煮 " + DAK + " 好 好食 。",
          "I hear you cook Chinese food very well.")
    s.say("They say you praise me too much: I'm no good!", "你 過獎 啫 ， 我 唔得 嘅 。", "You praise me too much. I'm no good!")
    s.say("Say he drives too fast.", "佢 揸車 揸 " + DAK + " 太 快 。", "He drives a car too fast.")
    s.say("Say your elder brother is very hard-working in his studies.", "我 哥哥 好 勤力 讀 書 。",
          "My elder brother is very industrious in his studies.")
    s.say("Ask when they began studying Cantonese.", "你 幾時 開始 學 廣東話 㗎 ？", "When did you begin studying Cantonese?")
    s.say("They say it was just three months ago that they began.", "三 個 月 之前 先至 開始 學 嘅 。",
          "It was just three months ago that I began.")
    s.character("勤力")
    out.append(s)
    return out
