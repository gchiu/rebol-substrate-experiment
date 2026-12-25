"""FSI Cantonese Basic Course, Volume 1 (1970), Lesson 5: a visit (pp. 104-126).

Mrs Wong drops in on her friend Mrs Cheung. The hostess offers a seat, a
cigarette, tea and cookies; the guest declines politely, accepts, and leaves.
Source sections: Basic Conversation (Buildup + Recapitulation), Pronunciation
(not converted: ai/aai drills are tape exercises), Notes A1-5 and B1-8,
Drills 1-13, Conversations for Listening (tape only), Say It in Cantonese.

Characters and Jyutping are this conversion's; the FSI text is in Yale
romanisation only. Source-era or uncertain forms are noted in WORDS and
listed for the tutor in docs/design/GL-LANG-CANTONESE-FSI-VOCAB.md.
"""
CHAPTER = 5
UNIT = {
    "mainUnitId": "main-1", "number": 5, "title": "FSI 5 — Visiting a friend",
    "level": "foundation", "sourceCourse": "FSI Cantonese Basic Course, Volume 1 (1970)",
    "sourceLessonNumber": 5, "sourcePages": "104-126",
    "description": ("Vocabulary-first conversion of FSI Lesson 5: hosting a guest, offering and politely "
                    "declining refreshments, and taking your leave. Covers the Basic Conversation, Notes, "
                    "Drills 1-13 and Say It in Cantonese."),
}

# chars -> (Jyutping, English, part of speech[, note]); "chars|jyut" keys pick a reading.
WORDS = {
    "主人": ("zyu2 jan4", "host; hostess", "noun"),
    "人客": ("jan4 haak3", "guest", "noun"),
    "坐": ("co5", "sit", "verb"),
    "隨便": ("ceoi4 bin2", "as you like; at your convenience", "adverb"),
    "啦": ("laa1", "particle: makes a polite suggestion", "particle"),
    "煙": ("jin1", "cigarette; tobacco", "noun"),
    "食煙": ("sik6 jin1", "smoke (a cigarette)", "verb"),
    "客氣": ("haak3 hei3", "polite; standing on ceremony", "adjective"),
    "唔使": ("m4 sai2", "no need to", "verb"),
    "唔好": ("m4 hou2", "don't (telling someone not to)", "verb"),
    "唔該": ("m4 goi1", "thank you (for a service or favour)", "phrase"),
    "飲": ("jam2", "drink", "verb"),
    "茶": ("caa4", "tea", "noun"),
    "餅": ("beng2", "cake; cookie", "noun"),
    "食": ("sik6", "eat", "verb"),
    "嘞": ("laak3", "particle: now, a change (lively)", "particle"),
    "試": ("si3", "try", "verb"),
    "吓": ("haa5", "verb suffix: a little, casually", "particle"),
    "真係": ("zan1 hai6", "really; truly", "adverb"),
    "咧": ("le1", "particle: I mean it (polite, definite)", "particle",
           "FSI lēh. Character and tone to confirm with the tutor."),
    "哎呀": ("aai1 jaa3", "oh dear! (dismay)", "interjection"),
    "點=w:點:clock": ("dim2", "o'clock", "classifier"),
    "要": ("jiu3", "must; need to", "verb"),
    "走": ("zau2", "leave; go", "verb"),
    "快": ("faai3", "fast; soon", "adjective"),
    "咁": ("gam3", "so (this much)", "adverb"),
    "而家": ("ji4 gaa1", "now", "adverb"),
    "踏": ("daap6", "(minute hand) on number ...: 5 minutes per number", "verb",
           "Telling the time: 十點踏七 = 10:35. Conversational; the tutor may prefer 十點三十五分."),
    "骨": ("gwat1", "quarter of an hour", "classifier", "一個骨 = 15 minutes; 三個骨 = 45 minutes."),
    "飯": ("faan6", "rice; a meal", "noun"),
    "食飯": ("sik6 faan6", "have a meal; eat", "verb"),
    "蘋果": ("ping4 gwo2", "apple", "noun"),
    "橙": ("caang2", "orange", "noun"),
    "蕉": ("ziu1", "banana", "noun", "FSI jīu; also 香蕉 hoeng1 ziu1."),
    "咖啡": ("gaa3 fe1", "coffee", "noun"),
    "汽水": ("hei3 seoi2", "soft drink", "noun"),
    "啤酒": ("be1 zau2", "beer", "noun"),
    "水": ("seoi2", "water", "noun"),
    "牛奶": ("ngau4 naai5", "milk", "noun"),
    "酒": ("zau2", "alcoholic drink; wine", "noun"),
    "呃": ("aak3", "particle: lively agreement (after good: OK!)", "particle",
           "FSI aak (a + k). Character to confirm with the tutor; some write 好吖."),
    "但係": ("daan6 hai6", "but", "conjunction"),
    "中文": ("zung1 man4", "Chinese (written language)", "noun"),
    "英文": ("jing1 man2", "English (language)", "noun"),
    "寫": ("se2", "write", "verb"),
    "學": ("hok6", "learn; study", "verb"),
    "使": ("sai2", "need to (in questions: need to or not?)", "verb"),
    "咩嘢": ("me1 je5", "what", "pronoun"),
    "朋友": ("pang4 jau5", "friend", "noun"),
    "邊個": ("bin1 go3", "who", "pronoun"),
    "我哋": ("ngo5 dei6", "we; us", "pronoun"),
    "都": ("dou1", "also; too", "adverb"),
    "何生": ("ho4 saang1", "Mr Ho", "name", "FSI Hòh Sàang: 生 is short for 先生."),
    "何太": ("ho4 taai2", "Mrs Ho", "name"),
    "少": ("siu2", "little; seldom", "adjective"),
}

WORDS_FIRST = ("New words first: listen, repeat, then say each word from its meaning.",
               "First the new words. Listen and repeat, then say each word from its meaning.")
ROLE = ("Role-play. Say each turn aloud in Cantonese, then reveal the answer to check.",)


def sessions(c, Session):
    out = []

    # ---- Session 1: the hostess offers a seat and a cigarette (BC 1-8) ----------------
    s = Session(c, 5, 1, "Sit anywhere you like",
                "Welcome a guest, offer a seat and a cigarette, and decline or accept politely.",
                ["Offer a guest a seat.", "Decline politely, and insist politely as a host."],
                ["Use 啦 to soften a request into a polite suggestion.", "Use 唔使 (no need) and 唔好 (don't)."])
    s.explain("FSI Lesson 5. Mrs Wong drops in to see her friend Mrs Cheung. Today: the hostess offers a seat and a cigarette.",
              "Lesson five. Mrs Wong drops in to see her friend, Mrs Cheung. "
              "In this session the hostess offers her a seat and a cigarette.")
    s.explain(*WORDS_FIRST)
    s.word("主人", "It means host, or hostess.")
    s.word("人客", "It means guest.")
    s.word("坐", "It means sit.")
    s.word("隨便", "It means as you like, or at your convenience.")
    s.word("啦", "It is a particle that turns a request into a polite suggestion.")
    s.review("唔該")
    s.explain("Put the words together. 隨便坐啦 (ceoi4 bin2 co5 laa1) is how a host says 'Sit anywhere you like.'",
              "Now put the words together into what the hostess says.")
    s.build("隨便 坐 啦 。", "Sit anywhere you like.")
    s.build("好|hou2 ， 唔該 。", "All right, thank you.", "Build the guest's reply: All right, thank you.")
    s.word("煙", "It means a cigarette, or tobacco.")
    s.word("食煙", "It means to smoke. Literally: eat tobacco.")
    s.word("客氣", "It means polite, or standing on ceremony.")
    s.word("唔使", "It means there is no need to.")
    s.word("唔好", "It means don't, when you tell someone not to do something.")
    s.build("食煙 啦 。", "Have a cigarette.")
    s.build("唔使 客氣 。", "No need to be polite. (No thanks.)")
    s.build("唔好 客氣 呀 。", "Don't be polite. (Do have one.)")
    s.build("唔使 唔該 。", "No need to thank me. (You're welcome.)")
    s.explain("Culture note: a host offers, the guest declines politely (唔使客氣), the host insists (唔好客氣呀), "
              "and the guest then accepts or declines. Offer with 啦: 食煙啦 rather than asking 'Do you want one?'",
              "A note on manners. The host offers, the guest declines politely, the host insists, "
              "and only then does the guest accept or decline.",
              "So offer with a polite suggestion rather than a yes or no question.")
    s.listen("唔使 客氣 。", "No need to be polite. (No thanks.)")
    s.listen("唔該 。", "Thank you.")
    s.explain("Grammar: 啦 softens a command into a suggestion: 坐啦 'do sit'. 唔使 + verb = there is no need to; "
              "唔好 + verb = don't. 唔使唔該 answers 唔該: 'no need for thanks'.",
              "Grammar. The particle at the end turns a command into a polite suggestion.",
              "No need to, plus a verb, says something is unnecessary. Don't, plus a verb, tells someone not to do it.")
    s.explain(*ROLE)
    s.say("You are the hostess. Tell your guest to sit anywhere she likes.", "隨便 坐 啦 。", "Sit anywhere you like.")
    s.say("You are the guest. Say: all right, thank you.", "好|hou2 ， 唔該 。", "All right, thank you.")
    s.say("Offer your guest a cigarette.", "食煙 啦 。", "Have a cigarette.")
    s.say("Decline politely: say there is no need to be polite.", "唔使 客氣 。", "No need to be polite. (No thanks.)")
    s.say("Insist, as the hostess: tell her not to be polite.", "唔好 客氣 呀 。", "Don't be polite. (Do have one.)")
    s.say("Your guest thanks you. Say there is no need for thanks.", "唔使 唔該 。", "You're welcome.")
    s.character("客氣")
    s.character("坐")
    out.append(s)

    # ---- Session 2: tea and cookies (BC 9-14; Notes B1, B4, B7) ------------------------
    s = Session(c, 5, 2, "Tea and cookies",
                "Offer tea and cookies, decline for now with 嘞, and decline firmly but politely with 真係…咧.",
                ["Offer tea and cookies.", "Say 'no thanks, not just now' and 'really, no thanks'."],
                ["Use 嘞 for a change of situation: 'now'.", "Use 吓 after a verb: 'have a try'.",
                 "Use 咧 to show you mean what you say."])
    s.explain("A servant brings in tea and cookies. The hostess offers them; the guest declines, then declines again.",
              "A servant brings in tea and cookies. The hostess offers them, and the guest politely declines.")
    s.explain(*WORDS_FIRST)
    s.word("飲", "It means drink.")
    s.word("茶", "It means tea.")
    s.word("食", "It means eat.")
    s.word("餅", "It means a cake, or a cookie.")
    s.review("唔使")
    s.review("客氣")
    s.build("飲 茶 啦 。", "Have some tea.")
    s.build("食 餅 啦 。", "Have some cookies.")
    s.word("嘞", "It is a particle for a change of situation. Here it means: not just now.")
    s.build("唔使 嘞 ， 唔該 。", "No thanks (not just now), thank you.")
    s.explain("嘞 (laak3) is 啦 (change) plus a lively glottal ending. 唔使嘞 = 'not necessary now': "
              "not that you never want a cookie, just not at the moment.",
              "This particle marks a change: it is now no longer necessary. It sounds lively and friendly.")
    s.word("試", "It means try.")
    s.word("吓", "It goes after a verb and makes it casual: do it a little.")
    s.build("試 吓 啦 。", "Try a little.")
    s.word("真係", "It means really, or truly.")
    s.word("咧", "It is a particle that shows you mean what you say, politely.")
    s.build("真係 唔使 客氣 咧 。", "No thanks — really.")
    s.explain("吓 (haa5) after a verb gives a casual air: 試吓 'give it a try'. 咧 (le1) adds 'I mean it': "
              "真係唔使客氣咧 is the guest's firm but polite third refusal.",
              "After a verb, this suffix makes it casual: give it a try.",
              "The final particle says the guest really means it, while staying polite.")
    s.listen("飲 茶 啦 。", "Have some tea.")
    s.explain(*ROLE)
    s.say("You are the hostess. Offer tea.", "飲 茶 啦 。", "Have some tea.")
    s.say("You are the guest. Thank her.", "唔該 。", "Thank you.")
    s.say("Offer the cookies.", "食 餅 啦 。", "Have some cookies.")
    s.say("Decline: not just now, thanks.", "唔使 嘞 ， 唔該 。", "No thanks (not just now), thank you.")
    s.say("Urge her casually to try one.", "試 吓 啦 。", "Try a little.")
    s.say("Decline firmly but politely: really, no thanks.", "真係 唔使 客氣 咧 。", "No thanks — really.")
    s.character("茶")
    s.character("飲")
    out.append(s)

    # ---- Session 3: taking your leave; telling the time (BC 15-20; Drill 13) ---------------
    s = Session(c, 5, 3, "I must be going",
                "Notice the time, say you must go, and answer a host who asks you to stay.",
                ["Say what time it is and that you must go.", "Ask a guest not to leave so soon."],
                ["Use 要 + verb: must.", "Tell the time with 點, 踏 and 個骨."])
    s.explain("They talk for a while; then the guest notices the time and prepares to leave.",
              "They talk for a while. Then the guest notices the time and gets ready to leave.")
    s.explain(*WORDS_FIRST)
    s.word("哎呀", "It is an exclamation of dismay: oh dear!")
    s.word("點=w:點:clock", "After a number it means o'clock.", english="o'clock")
    s.build("哎呀 ！ 五 點=w:點:clock 嘞 。", "Oh dear! It's five o'clock.")
    s.word("要", "It means must, or need to.")
    s.word("走", "It means leave, or go.")
    s.build("我 要 走 嘞 。", "I must be going.")
    s.word("咁", "It means so, as in so much or so soon.")
    s.word("快", "It means fast, or soon.")
    s.build("唔好 咁 快 走 啦 ！", "Don't go so soon!")
    s.build("唔係 呀 —— 真係 要 走 嘞 。", "No — I really must go.")
    s.explain("要 + verb = must: 我要走嘞 'I must be going (now)'. 嘞 shows the change: it is time to go.",
              "The word must goes before the verb. The final particle shows the change: now it is time to go.")
    s.listen("我 要 走 嘞 。", "I must be going.")
    s.explain("Telling the time: after the hour, 踏 + the number the minute hand points to (5 minutes each): "
              "十點踏七 = 10:35. 一個骨 = a quarter hour: 八點一個骨 = 8:15, 三點三個骨 = 3:45.",
              "Telling the time. After the hour, say the number the minute hand points to. Each number is five minutes.",
              "A quarter of an hour has its own word.")
    s.word("而家", "It means now.")
    s.word("踏", "Before the number on the clock face it gives the minutes: five for each number.")
    s.word("骨", "It means a quarter of an hour. One quarter, three quarters.")
    s.build("而家 十 點=w:點:clock 踏 七 。", "It's 10:35 now.", "Build the sentence: it is ten thirty five now.")
    s.build("而家 八 點=w:點:clock 一 個 骨 。", "It's 8:15 now.", "Build the sentence: it is a quarter past eight now.")
    s.explain(*ROLE)
    s.say("Oh dear! It's 1:35. Say it, and that you must go.", "哎呀 ！ 而家 一 點=w:點:clock 踏 七 。 我 要 走 嘞 。",
          "Oh dear! It's 1:35 now. I must be going.",
          "Say: oh dear, it is one thirty five now, and you must go.")
    s.say("You are the host. Ask her not to go so soon.", "唔好 咁 快 走 啦 ！", "Don't go so soon!")
    s.say("Say no, you really must go.", "唔係 呀 —— 真係 要 走 嘞 。", "No — I really must go.")
    s.say("Oh dear! It's 3:45. Say it, and that you must go.", "哎呀 ！ 而家 三 點=w:點:clock 三 個 骨 。 我 要 走 嘞 。",
          "Oh dear! It's 3:45 now. I must be going.", "Say: oh dear, it is three forty five, and you must go.")
    s.say("Oh dear! It's 6:50. Say it, and that you must go.", "哎呀 ！ 而家 六 點=w:點:clock 踏 十 。 我 要 走 嘞 。",
          "Oh dear! It's 6:50 now. I must be going.", "Say: oh dear, it is six fifty, and you must go.")
    s.say("It's 12:20. Say the time.", "而家 十二 點=w:點:clock 踏 四 。", "It's 12:20 now.",
          "Say that it is twenty past twelve now.")
    s.character("走")
    out.append(s)

    # ---- Session 4: food and drink (Drills 1-4) ----------------------------------------
    s = Session(c, 5, 4, "Have some coffee",
                "Offer food and drink by name, and ask whether someone would like a drink.",
                ["Offer rice, fruit and drinks.", "Ask: would you like a soft drink?"],
                ["食 + food 啦, 飲 + drink 啦: polite offers.", "Verb 唔 verb: a yes-or-no question."])
    s.explain("FSI Drills 1-4: offer different food and drinks with the same pattern.",
              "Now offer different food and drinks with the same pattern.")
    s.explain(*WORDS_FIRST)
    s.word("飯", "It means rice, or a meal.")
    s.word("食飯", "It means have a meal. Literally: eat rice.")
    s.word("蘋果", "It means apple.")
    s.word("橙", "It means orange.")
    s.word("蕉", "It means banana.")
    s.build("食飯 啦 。", "Dinner is ready; come and eat.")
    s.build("食 蘋果 啦 。", "Have an apple.")
    s.word("咖啡", "It means coffee.")
    s.word("汽水", "It means a soft drink.")
    s.word("啤酒", "It means beer.")
    s.word("水", "It means water.")
    s.word("牛奶", "It means milk.")
    s.word("酒", "It means wine, or any alcoholic drink.")
    s.build("飲 咖啡 啦 。", "Have some coffee.")
    s.build("飲 牛奶 啦 。", "Have some milk.")
    s.explain("Yes-or-no questions: verb + 唔 + verb. 飲唔飲汽水呀？ = 'Would you like a soft drink?' "
              "(Note: a choice question invites a polite 'no'; with food at hand, 飲茶啦 is kinder.)",
              "To ask a yes or no question, say the verb, then not, then the verb again.",
              "But a yes or no offer invites a polite no, so a host usually just says: have some.")
    s.build("飲 唔 飲 汽水 呀 ？", "Would you like a soft drink?")
    s.listen("飲 咖啡 啦 。", "Have some coffee.")
    s.explain("Substitution: say each offer in Cantonese.", "Substitution practice. Say each offer in Cantonese.")
    s.say("Tell everyone that dinner is ready.", "食飯 啦 。", "Dinner is ready; come and eat.")
    s.say("Offer an orange.", "食 橙 啦 。", "Have an orange.")
    s.say("Offer a banana.", "食 蕉 啦 。", "Have a banana.")
    s.say("Offer some water.", "飲 水 啦 。", "Have some water.")
    s.say("Offer a beer.", "飲 啤酒 啦 。", "Have a beer.")
    s.say("Offer a drink (alcohol).", "飲 酒 啦 。", "Have a drink.")
    s.say("Ask if she would like a beer.", "飲 唔 飲 啤酒 呀 ？", "Would you like a beer?")
    s.say("Ask if she would like some milk.", "飲 唔 飲 牛奶 呀 ？", "Would you like some milk?")
    s.character("蘋果")
    s.character("水")
    out.append(s)

    # ---- Session 5: accepting and declining (Drills 5, 7, 8, 9, 11; Notes B3, B6) -------------
    s = Session(c, 5, 5, "Yes please, no thanks",
                "Accept with 好呃，唔該, decline with 唔飲嘞 / 唔食嘞, and tell someone not to do something.",
                ["Accept or decline an offer.", "Say 'don't smoke' politely and abruptly."],
                ["好呃: OK, agreed.", "Without 啦 an imperative is a command: 唔好食煙！"])
    s.explain("FSI Drills 5, 7, 8, 9 and 11: accepting, declining, and telling someone not to do something.",
              "Now practise accepting, declining, and telling someone not to do something.")
    s.explain(*WORDS_FIRST)
    s.word("呃", "It is a lively particle. With good it means: OK, agreed.")
    s.word("少", "It means little, or seldom.")
    s.build("好|hou2 呃 。 唔該 。", "OK. Thanks.")
    s.build("唔 飲 嘞 ， 唔該 。", "No thanks, not right now.")
    s.build("唔 食 嘞 ， 唔該 。", "Not just now, thanks.")
    s.build("少 食 。", "I don't smoke. (Literally: seldom smoke.)",
            "Build the polite way to say you don't smoke. Literally: seldom smoke.")
    s.explain("好呃 (hou2 aak3) is a set phrase: 'OK, agreed', said before a pause: 好呃。唔該。 "
              "Compare 好，唔該 'OK, thanks' without a pause. A non-smoker refuses a cigarette with 少食.",
              "Good with this particle is a set phrase for OK, agreed, followed by a pause.",
              "A non smoker turns down a cigarette by saying: seldom smoke.")
    s.explain("Without 啦, a request becomes an order: 唔好食煙！ 'Don't smoke!' (to a child). "
              "With 啦 it is a polite request: 唔好食煙啦。 'Please don't smoke.'",
              "Without the softening particle, a request sounds like an order, as a parent might say to a child.",
              "With it, the request is polite.")
    s.build("唔好 食煙 ！", "Don't smoke!")
    s.build("唔好 食煙 啦 。", "Please don't smoke.")
    s.explain("Respond: nod = accept with 好呃。唔該。; shake = decline with 唔 + verb + 嘞，唔該。",
              "Respond to each offer. If you nod, accept. If you shake your head, decline politely.")
    s.say("Have some coffee? (You nod.)", "好|hou2 呃 。 唔該 。", "OK. Thanks.", "The hostess offers coffee, and you nod. Accept.")
    s.say("Have a soft drink? (You shake your head.)", "唔 飲 嘞 ， 唔該 。", "No thanks, not right now.",
          "She offers a soft drink, and you shake your head. Decline politely.")
    s.say("Have an orange? (You shake your head.)", "唔 食 嘞 ， 唔該 。", "Not just now, thanks.",
          "She offers an orange, and you shake your head. Decline politely.")
    s.say("Have a cigarette? (You don't smoke.)", "少 食 。", "I don't smoke.",
          "She offers a cigarette, but you don't smoke. Say so the colloquial way.")
    s.say("Tell a child abruptly: don't drink beer!", "唔好 飲 啤酒 ！", "Don't drink beer!",
          "Tell a child, abruptly, not to drink beer.")
    s.say("Ask a guest politely not to smoke.", "唔好 食煙 啦 。", "Please don't smoke.")
    s.explain("Conversation (Drill 11): offer — decline — insist — accept or decline firmly.",
              "A full exchange. The host offers, the guest declines, the host insists, and the guest answers.")
    s.say("As the host, offer an apple.", "食 蘋果 啦 。", "Have an apple.")
    s.say("As the guest, decline politely.", "唔使 客氣 。", "No thanks.")
    s.say("As the host, insist that she has one.", "唔好 客氣 呀 。", "Oh, do have some.")
    s.say("As the guest, shake your head: really not.", "我 真係 唔 食 咧 。", "No thanks, really not.",
          "Shake your head. Say that you really won't have any.")
    s.say("The host offers a beer, you decline, and the host insists. Say you really won't drink.",
          "我 真係 唔 飲 咧 。", "No thanks, I really won't drink.",
          "You are the guest. After the host insists, say that you really won't drink.")
    s.character("少")
    out.append(s)

    # ---- Session 6: but; must, needn't (Drill 6; Note B8) -------------------------------
    s = Session(c, 5, 6, "Tea, but not coffee",
                "Contrast what someone does and doesn't do with 但係, and say what you must or needn't do.",
                ["Say he drinks tea but not coffee.", "Say what you have to study now, or needn't."],
                ["但係 + 唔 + verb.", "要 (must), 唔使 (needn't), 使唔使 (need to?)."])
    s.explain("FSI Drill 6 and Note B8: but; must and needn't.", "Now: but, must, and need not.")
    s.explain(*WORDS_FIRST)
    s.word("但係", "It means but.")
    s.build("佢 飲 茶 ， 但係 唔 飲 咖啡 。", "He drinks tea, but not coffee.")
    s.word("寫", "It means to write, as with a pen.")
    s.word("中文", "It means written Chinese.")
    s.word("英文", "It means English.")
    s.build("佢 識 寫 中文 ， 但係 唔 識 寫 英文 。", "He can write Chinese, but not English.")
    s.explain("The subject is not repeated after 但係: 佢飲茶，但係唔飲咖啡。",
              "After but, you don't need to repeat he.")
    s.listen("佢 飲 茶 ， 但係 唔 飲 咖啡 。", "He drinks tea, but not coffee.")
    s.say("He drinks soft drinks, but not beer.", "佢 飲 汽水 ， 但係 唔 飲 啤酒 。", "He drinks soft drinks, but not beer.",
          "Say that he drinks soft drinks, but not beer.")
    s.say("He drinks coffee, but not tea.", "佢 飲 咖啡 ， 但係 唔 飲 茶 。", "He drinks coffee, but not tea.",
          "Say that he drinks coffee, but not tea.")
    s.say("He eats apples, but not oranges.", "佢 食 蘋果 ， 但係 唔 食 橙 。", "He eats apples, but not oranges.",
          "Say that he eats apples, but not oranges.")
    s.say("He eats cookies, but doesn't drink tea.", "佢 食 餅 ， 但係 唔 飲 茶 。", "He eats cookies, but doesn't drink tea.",
          "Say that he eats cookies, but doesn't drink tea.")
    s.explain("要 + verb = must. To say 'needn't', use 唔使 + verb (not 唔要). To ask 'do you need to?', use 使唔使 + verb.",
              "Must goes before the verb. For need not, Cantonese does not negate must: it uses no need to.",
              "To ask whether something is necessary, use need, not, need.")
    s.word("學", "It means learn, or study.")
    s.word("使", "It means need to. You hear it in the question: need to or not?")
    s.build("我 而家 要 學 英文 。", "I have to study English now.")
    s.build("我 而家 唔使 學 英文 。", "I don't have to study English now.")
    s.build("你 而家 使 唔 使 學 英文 呀 ？", "Do you have to study English now?")
    s.say("Say you have to leave now.", "我 而家 要 走 嘞 。", "I have to leave now.")
    s.say("Say you don't have to leave yet.", "我 而家 唔使 走 。", "I don't have to leave now.")
    s.say("Ask if she has to leave now.", "你 而家 使 唔 使 走 呀 ？", "Do you have to leave now?")
    s.character("英文")
    out.append(s)

    # ---- Session 7: what will you have? (Drills 10, 12; Say It; full conversation) ------------
    s = Session(c, 5, 7, "What would you like to drink?",
                "Ask what someone will drink, order for others, and play the whole visit.",
                ["Ask what someone would like to drink.", "Take a drinks order as a waiter."],
                ["咩嘢 in place of the thing asked about.", "係唔係都 + verb: also … ?"])
    s.explain("FSI Drills 10 and 12, Say It in Cantonese, and the whole visit.",
              "Asking what people will drink, taking an order, and finally the whole visit.")
    s.explain(*WORDS_FIRST)
    s.word("咩嘢", "It means what.")
    s.build("你 飲 咩嘢 呀 ？", "What would you like to drink?")
    s.explain("Culture note: rather than a yes/no offer, ask 飲啲咩嘢呀？ 'What will you have to drink?' "
              "The question word stands where the answer goes: 你飲咩嘢呀？ — 我飲茶。",
              "A good host asks what the guest will drink, rather than whether she wants a drink.",
              "The question word stands where the answer will go.")
    s.build("飲 啲 咩嘢 呀 ？", "What will you have to drink?")
    s.word("朋友", "It means friend.")
    s.word("邊個", "It means who.")
    s.word("我哋", "It means we, or us.")
    s.build("你 朋友 飲 咩嘢 呀 ？", "What would your friend like to drink?")
    s.build("邊個 飲 酒 呀 ？", "Who is drinking alcohol?")
    s.say("Ask what his friend will drink.", "佢 朋友 飲 咩嘢 呀 ？", "What would his friend like to drink?")
    s.say("Say that we and our friends will drink wine.", "我哋 朋友 飲 酒 。", "Our friends will have wine.",
          "Say that our friends will have wine.")
    s.word("都", "It means also, as in: me as well.")
    s.word("何生", "It means Mr Ho.")
    s.word("何太", "It means Mrs Ho.")
    s.explain("A waiter asks: 小姐係唔係都飲茶呀？ 'Will the young lady have tea too?' — 唔係。佢飲咖啡。 'No, she'll have coffee.'",
              "To ask: will she have it too, say: is it or not, also, then the verb.")
    s.build("小姐 係 唔係 都 飲 茶 呀 ？", "Will the young lady have tea too?")
    s.explain("Role-play: you are the waiter, then the customer.", "Role-play. First you are the waiter, then the customer.")
    s.say("As the waiter, ask Mr Ho what he will have.", "何生 飲 咩嘢 呀 ？", "What will you have, Mr Ho?")
    s.say("As the customer, say you'll have beer.", "我 飲 啤酒 。", "I'll have beer.")
    s.say("As the waiter, ask: will Mrs Ho have beer too?", "何太 係 唔係 都 飲 啤酒 呀 ？", "Will Mrs Ho have beer too?",
          "Ask whether Mrs Ho will have beer too.")
    s.say("As the customer, say: no, she'll have a soft drink.", "唔係 。 佢 飲 汽水 。", "No. She'll have a soft drink.")
    s.explain("Say it in Cantonese (FSI V): the whole visit.", "Say it in Cantonese. The whole visit, from arrival to goodbye.")
    s.say("Offer your guest tea.", "飲 茶 啦 。", "Have some tea.")
    s.say("It's 6:30 and you have to go. (6:30: the minute hand on 6.)", "而家 六 點=w:點:clock 踏 六 。 我 要 走 嘞 。",
          "It's 6:30. I have to go.", "Say it is six thirty and you have to go.")
    s.say("As the host, say: don't go so soon!", "唔好 咁 快 走 啦 ！", "Don't go so soon!")
    s.say("As the guest, say: no, I really have to go.", "唔係 呀 —— 真係 要 走 嘞 。", "No — I really have to go.")
    s.character("朋友")
    out.append(s)
    return out
