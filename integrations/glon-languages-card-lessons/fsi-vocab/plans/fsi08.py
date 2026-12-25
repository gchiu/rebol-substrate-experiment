"""FSI Cantonese Basic Course, Volume 1 (1970), Lesson 8: buying socks (pp. 176-199).

A customer buys white socks in a department store: sizes, colours, cheap and
pretty, 'a bit bigger', sold out. The grammar is 有/冇, adjectives as
predicates (with 好, 幾, 唔係幾), 又…又, Adj + 啲 'a bit -er', Adj + 嘅 'the
… one(s)', two-syllable choice questions (鍾唔鍾意), 邊 + measure 'which',
the 'I suppose' particle 啊, and 你話…? 'do you think…?'.
Source sections: Basic Conversation, Pronunciation (not converted: final
contrasts are tape drills), Notes 1-9, Drills 1-16, Say It in Cantonese.
Not converted: Drill 12 (話 waa2 'you said …?' echo questions).
"""
CHAPTER = 8
UNIT = {
    "mainUnitId": "main-1", "number": 8, "title": "FSI 8 — Sizes, colours and prices",
    "level": "foundation", "sourceCourse": "FSI Cantonese Basic Course, Volume 1 (1970)",
    "sourceLessonNumber": 8, "sourcePages": "176-199",
    "description": ("Vocabulary-first conversion of FSI Lesson 8: asking whether a shop has something, sizes and "
                    "colours, describing things with adjectives, 'a bit bigger', 'which one' and 'sold out'. "
                    "Covers the Basic Conversation, Notes 1-9, Drills 1-16 and Say It in Cantonese."),
}

WORDS = {
    "呢": ("ni1", "this (before a measure word)", "determiner"),
    "短": ("dyun2", "short", "adjective"),
    "短襪": ("dyun2 mat6", "socks (ankle socks)", "noun", "FSI dyún maht."),
    "白": ("baak6", "white", "adjective"),
    "有": ("jau5", "have; there is, there are", "verb"),
    "冇": ("mou5", "not have; there isn't, there aren't", "verb"),
    "賣": ("maai6", "sell", "verb"),
    "着": ("zoek3", "wear (clothes, shoes)", "verb"),
    "㗎": ("gaa3", "particle: it is so (explaining, or asking for an explanation)", "particle"),
    "號": ("hou6", "number; size", "noun"),
    "幾": ("gei2", "quite, rather (before an adjective); what (number)? (before a measure)", "adverb"),
    "平": ("peng4", "cheap", "adjective"),
    "靚": ("leng3", "pretty; good-looking; nice", "adjective"),
    "又": ("jau6", "also; (twice) both … and …", "adverb"),
    "鍾意": ("zung1 ji3", "like; like to", "verb"),
    "鍾": ("zung1", "like (first syllable, in the question: like or not?)", "verb",
          "Two-syllable choice question: 鍾唔鍾意 (FSI jùng mhjùngyi). 鍾意唔鍾意 is also heard."),
    "大": ("daai6", "big; large", "adjective"),
    "晒": ("saai3", "completely; all (after a verb)", "particle"),
    "對唔住": ("deoi3 m4 zyu6", "sorry; excuse me", "phrase"),
    "黑色": ("hak1 sik1", "black (colour)", "noun"),
    "白色": ("baak6 sik1", "white (colour)", "noun"),
    "好唔好": ("hou2 m4 hou2", "is that all right? OK?", "phrase"),
    "嘅": ("ge3", "the … one(s): after an adjective or price, standing for the noun", "particle"),
    "邊": ("bin1", "which (before a measure word)", "determiner"),
    "種": ("zung2", "kind; type", "classifier"),
    "打|daa1": ("daa1", "dozen", "classifier", "FSI dā; from English 'dozen'. Not 打 daa2 'hit'."),
    "啊": ("aa4", "particle: I suppose, I take it (you know the answer)", "particle",
          "FSI àh. Also written 吖 or 呀; character to confirm with the tutor."),
    "咁多": ("gam3 do1", "so many; so much", "phrase"),
    "長": ("coeng4", "long", "adjective"),
    "貴": ("gwai3", "expensive", "adjective"),
    "舊": ("gau6", "old (not new)", "adjective"),
    "新": ("san1", "new", "adjective"),
    "冷衫|laang1 saam1": ("laang1 saam1", "sweater; jumper", "noun",
                         "FSI lāangsāam. The shared lexicon has laang5 saam1; tutor to confirm."),
    "細": ("sai3", "small", "adjective"),
    "日本": ("jat6 bun2", "Japan; Japanese", "noun"),
    "好食": ("hou2 sik6", "tasty (to eat)", "adjective"),
    "好飲": ("hou2 jam2", "tasty (to drink)", "adjective"),
    "啱": ("ngaam1", "right; correct; first syllable of 'fits well'", "adjective"),
    "啱着": ("ngaam1 zoek3", "fits well (clothes)", "adjective", "FSI ngāamjeuk / āamjeuk."),
    "話": ("waa6", "say; think (in a question: do you think…?)", "verb"),
    "闊": ("fut3", "wide", "adjective"),
    "窄": ("zaak3", "narrow", "adjective"),
    "長衫": ("coeng4 saam1", "cheongsam", "noun"),
    "短褲": ("dyun2 fu3", "shorts", "noun"),
    "英國": ("jing1 gwok3", "Britain; British", "noun"),
    "美國": ("mei5 gwok3", "America; American", "noun"),
}

WORDS_FIRST = ("New words first: listen, repeat, then say each word from its meaning.",
               "First the new words. Listen and repeat, then say each word from its meaning.")
ROLE = ("Role-play. Say each turn aloud in Cantonese, then reveal the answer to check.",)
LAAN = "冷衫=w:冷衫:laang1-saam1"


def sessions(c, Session):
    out = []

    # ---- Session 1: do you have white socks? (BC 1-6; Note 1) -----------------------------------
    s = Session(c, 8, 1, "Do you have white socks?",
                "Ask whether a shop has something, and answer questions about who it is for and what size.",
                ["Ask 'do you have … for sale?'", "Say what size you wear."],
                ["有 'have', 冇 'not have'; 有冇…? asks 'do you have…?'", "係唔係…㗎? asks for an explanation."])
    s.explain("FSI Lesson 8. A customer is buying socks in a department store. Today: do you have white socks, "
              "and what size?",
              "Lesson eight. A customer is buying socks in a department store. "
              "In this session: do you have white socks, and what size?")
    s.explain(*WORDS_FIRST)
    s.word("短", "It means short.")
    s.word("短襪", "It means socks: short socks.")
    s.word("白", "It means white.")
    s.word("有", "It means have, or there is.")
    s.word("冇", "It means not have, or there isn't.")
    s.explain("有 'have' has its own negative: 冇 'not have' (never 唔有). 有冇…? 'have or not?' asks "
              "'do you have…?' or 'is there…?'",
              "Have has its own negative, not have. Have, not have, asks: do you have? Or: is there?")
    s.build("有 冇 白 短襪 ？", "Do you have white socks?")
    s.review("賣")
    s.build("有 冇 白 短襪 賣 呀 ？", "Do you have white socks for sale?")
    s.build("有 。", "Yes, we have.")
    s.word("着", "It means wear, for clothes and shoes.")
    s.word("㗎", "It is a particle that explains, or asks for an explanation.")
    s.build("係 唔係 你 着 㗎 ？", "Are they for you?", "Build the clerk's question: are they for you to wear?")
    s.build("係 。", "That's right.")
    s.word("號", "It means a number, or a size.")
    s.review("幾")
    s.build("着 幾 號 呀 ？", "What size do you wear?")
    s.build("九 號 。", "Size nine.")
    s.listen("有 冇 白 短襪 賣 呀 ？", "Do you have white socks for sale?")
    s.explain(*ROLE)
    s.say("You are the customer. Ask if they have white socks for sale.", "有 冇 白 短襪 賣 呀 ？",
          "Do you have white socks for sale?")
    s.say("You are the clerk. Say yes, and ask if they are for her.", "有 。 係 唔係 你 着 㗎 ？",
          "Yes. Are they for you?")
    s.say("As the customer, say that's right.", "係 。", "That's right.")
    s.say("As the clerk, ask what size she wears.", "着 幾 號 呀 ？", "What size do you wear?")
    s.say("As the customer, say size nine.", "九 號 。", "Size nine.")
    s.character("有")
    s.character("白")
    out.append(s)

    # ---- Session 2: cheap and pretty (BC 7-12; Notes 2, 4) ----------------------------------------
    s = Session(c, 8, 2, "Cheap and pretty",
                "Describe things with adjectives, say 'both … and …', and ask whether someone likes them.",
                ["Say something is both cheap and pretty.", "Ask 'do you like them?' and say 'quite nice, but…'."],
                ["Adjectives need no 'is': 呢啲好靚.", "又…又… 'both … and …'.",
                 "Two-syllable verbs: 鍾唔鍾意? 'like or not?'"])
    s.explain("The clerk brings out some socks.", "The clerk brings out some socks for the customer.")
    s.explain(*WORDS_FIRST)
    s.word("平", "It means cheap.")
    s.word("靚", "It means pretty, or nice.")
    s.word("又", "It means also. Twice, it means both, and.")
    s.build("呢 啲 又 平 又 靚 。", "These are both cheap and pretty.")
    s.explain("Adjectives work like verbs: no 'is' is needed. 呢啲好靚 'these (are) very pretty'. "
              "With two adjectives use 又…又…: 又平又靚 'both cheap and pretty'.",
              "Adjectives work like verbs, so no word for is is needed. With two adjectives, use also, twice: both cheap and pretty.")
    s.word("鍾意", "It means like, or like to.")
    s.word("鍾", "It is the first half of like. You use it alone in the question: like or not?")
    s.build("你 鍾 唔 鍾意 呀 ？", "Do you like them?")
    s.explain("A two-syllable verb or adjective makes its choice question with only the first syllable before 唔: "
              "鍾唔鍾意? 'like or not?' You will also hear 鍾意唔鍾意?",
              "With a two syllable word, the choice question puts only the first syllable before not: like, not like?")
    s.word("大", "It means big.")
    s.build("幾 好|hou2 ， 但係 唔 夠 大 。", "They're quite nice, but they're not big enough.")
    s.explain("幾 before an adjective means 'quite': 幾好 'quite nice'. 唔夠大 'not big enough'.",
              "Before an adjective, this word means quite: quite nice. Not enough big means not big enough.")
    s.listen("呢 啲 又 平 又 靚 。", "These are both cheap and pretty.")
    s.explain(*ROLE)
    s.say("You are the clerk. Say these are both cheap and pretty, and ask if she likes them.",
          "呢 啲 又 平 又 靚 。 你 鍾 唔 鍾意 呀 ？", "These are both cheap and pretty. Do you like them?")
    s.say("As the customer, say they are quite nice, but not big enough.",
          "幾 好|hou2 ， 但係 唔 夠 大 。", "They're quite nice, but they're not big enough.")
    s.say("Say this pair of shoes is both cheap and pretty.", "呢 對 鞋 又 平 又 靚 。", "These shoes are both cheap and pretty.")
    s.character("平")
    s.character("大")
    out.append(s)

    # ---- Session 3: a bit bigger; sold out (BC 13-16; Notes 2f, 3) --------------------------------
    s = Session(c, 8, 3, "A bit bigger, please",
                "Ask for a bigger one, apologise that something is sold out, and suggest another colour.",
                ["Ask 'do you have bigger ones?'", "Say 'sorry, they're all sold out' and 'would black be all right?'"],
                ["Adjective + 啲 = 'a bit -er': 大啲.", "Adjective + 嘅 = 'the … one(s)': 大啲嘅.",
                 "Verb + 晒 = completely: 賣晒 'all sold'."])
    s.explain("The customer wants bigger socks.", "The customer wants bigger socks.")
    s.review("啲")
    s.build("大 啲", "a little bigger")
    s.word("嘅", "After an adjective it makes a noun: the big one, or the bigger ones.")
    s.build("大 啲 嘅", "a bigger one; bigger ones")
    s.build("有 冇 大 啲 嘅 呢|ne1 ？", "Do you have any bigger ones, then?")
    s.explain("啲 after an adjective means 'a little', or '-er': 大啲 'a bit bigger'. 嘅 turns it into a noun: "
              "大啲嘅 'bigger one(s)'. 呢 at the end: 'then?', continuing the topic.",
              "After an adjective, this measure word means a little, or bigger. The next particle makes it a noun: bigger ones.",
              "The particle at the end means: then?")
    s.word("晒", "After a verb it means completely: all of it.")
    s.build("賣 晒 嘞 。", "All sold out.")
    s.review("對唔住")
    s.build("對唔住 ， 大 啲 嘅 都 賣 晒 嘞 。", "I'm sorry, the larger ones are all sold out.")
    s.word("黑色", "It means black, the colour.")
    s.word("好唔好", "It means: is that all right? OK?")
    s.build("黑色 ， 好唔好 呀 ？", "Would black be all right?")
    s.build("黑色 都 好|hou2 靚 㗎 。", "The black are very pretty too.")
    s.build("好|hou2 呃 。", "All right.")
    s.listen("對唔住 ， 大 啲 嘅 都 賣 晒 嘞 。", "I'm sorry, the larger ones are all sold out.")
    s.explain(*ROLE)
    s.say("As the customer, ask if they have any bigger ones.", "有 冇 大 啲 嘅 呢|ne1 ？", "Do you have any bigger ones, then?")
    s.say("As the clerk, apologise: the bigger ones are all sold out.", "對唔住 ， 大 啲 嘅 都 賣 晒 嘞 。",
          "I'm sorry, the larger ones are all sold out.")
    s.say("Ask if black would be all right.", "黑色 ， 好唔好 呀 ？", "Would black be all right?")
    s.say("Say the black ones are very pretty too.", "黑色 都 好|hou2 靚 㗎 。", "The black are very pretty too.")
    s.say("As the customer, agree.", "好|hou2 呃 。", "All right.")
    s.character("黑色")
    out.append(s)

    # ---- Session 4: which kind? half a dozen (BC 17-22; Notes 5, 8, 9) ---------------------------
    s = Session(c, 8, 4, "Which ones do you want?",
                "Compare two prices, ask and answer 'which ones?', and say 'not so many'.",
                ["Ask 'which kind do you want?'", "Say 'you'll take half a dozen, I suppose' and 'not so many'."],
                ["邊 + measure = which: 邊種, 邊條.", "啊 at the end: 'I suppose'.", "唔使咁多 'not so many'."])
    s.explain("Two kinds of socks, two prices.", "Two kinds of socks, at two prices.")
    s.explain(*WORDS_FIRST)
    s.build("呢 啲 三 蚊 ， 呢 啲 三 個 半 。", "These are three dollars, these are $3.50.")
    s.word("邊", "It means which. It goes before a measure word.")
    s.word("種", "It means a kind, or type.")
    s.build("你 愛 邊 種 呢|ne1 ？", "Which ones do you want?")
    s.build("愛 三 個 半 嘅 啦 。", "I'd like the $3.50 ones.")
    s.word("打|daa1", "It means a dozen.")
    s.review("半")
    s.word("啊", "At the end it means: I suppose. You expect the other person to agree.")
    s.build("買 半 打|daa1 啊 。", "You'll take half a dozen, I suppose.")
    s.word("咁多", "It means so many, or so much.")
    s.build("唔使 咁多 。 三 對 夠 嘞 。", "I don't need so many. Three pairs are enough.")
    s.explain("邊 'which' goes before a measure, like 呢 and 嗰: 邊種 'which kind', 邊條 'which one'. "
              "啊 (aa4) at the end says 'I suppose so': the speaker expects agreement.",
              "Which goes before a measure word, like this and that: which kind, which one.",
              "The particle at the end says: I suppose. The speaker expects you to agree.")
    s.listen("你 愛 邊 種 呢|ne1 ？", "Which ones do you want?")
    s.explain(*ROLE)
    s.say("As the clerk, say these are three dollars and these are three fifty.", "呢 啲 三 蚊 ， 呢 啲 三 個 半 。",
          "These are $3, these are $3.50.")
    s.say("Ask which ones she wants.", "你 愛 邊 種 呢|ne1 ？", "Which ones do you want?")
    s.say("As the customer, ask for the three fifty ones.", "愛 三 個 半 嘅 啦 。", "I'd like the $3.50 ones.")
    s.say("As the clerk, say: half a dozen, I suppose.", "買 半 打|daa1 啊 。", "You'll take half a dozen, I suppose.")
    s.say("As the customer, say not so many: three pairs are enough.", "唔使 咁多 。 三 對 夠 嘞 。",
          "I don't need so many. Three pairs are enough.")
    s.say("Say you want to buy two ties, then ask which two.", "我 想 買 兩 條 呔 。 買 邊 兩 條 呢|ne1 ？",
          "I want to buy two ties. Which two?")
    s.character("種")
    out.append(s)

    # ---- Session 5: long, expensive, new (Notes 2, 7; Drills 1, 2, 4) -------------------------------
    s = Session(c, 8, 5, "Long, expensive, new",
                "Use adjectives before nouns and as predicates, with 好, 幾 and 唔係幾.",
                ["Describe trousers, cloth, pencils and sweaters.", "Say 'very', 'quite' and 'not very'."],
                ["One-syllable adjective + noun: 長褲, 新冷衫.", "好 / 幾 / 唔係幾 + adjective.",
                 "A modified adjective adds 嘅 before the noun: 好貴嘅鉛筆."])
    s.explain("More adjectives, before nouns and after them.", "More adjectives, before nouns and after them.")
    s.explain(*WORDS_FIRST)
    s.word("長", "It means long.")
    s.build("有 條 黑色 嘅 長 褲 。", "Have a pair of black slacks.")
    s.word("貴", "It means expensive.")
    s.build("唔係 幾 貴 。", "Not very expensive.")
    s.word("日本", "It means Japan, or Japanese.")
    s.build("啲 日本 布 唔係 幾 貴 。", "The Japanese cloth is not very expensive.")
    s.build("我 有 枝 好|hou2 貴 嘅 長 鉛筆 。", "I have a very expensive long pencil.")
    s.word("新", "It means new.")
    s.word("舊", "It means old: not new.")
    s.word(LAAN.split("=")[0] + "|laang1 saam1", "It means a sweater, or jumper.")
    s.build("我 件 新 " + LAAN + " 好|hou2 貴 。", "My new sweater is very expensive.")
    s.build("枝 舊 原子筆", "the old ballpoint pen")
    s.word("細", "It means small.")
    s.build("呢 啲 幾 細 。", "These are quite small.")
    s.explain("A one-syllable adjective goes straight before its noun: 長褲 'long trousers', 新冷衫 'new sweater'. "
              "With 好 or 幾 in front, add 嘅: 好貴嘅鉛筆 'a very expensive pencil'. 我件新冷衫 'my new sweater': "
              "a measure after 我 makes it 'my'.",
              "A one syllable adjective goes straight before its noun: long trousers, a new sweater.",
              "With very or quite in front, add the particle before the noun: a very expensive pencil.")
    s.explain("好, 幾 and 唔係幾 grade an adjective: 好平 'very cheap', 幾平 'quite cheap', 唔係幾平 'not very cheap', "
              "唔平 'not cheap'.",
              "Very, quite, not very, and not, before an adjective.")
    s.listen("啲 日本 布 唔係 幾 貴 。", "The Japanese cloth is not very expensive.")
    s.explain(*ROLE)
    s.say("Say those slacks are very cheap.", "嗰 條 褲 好|hou2 平 。", "Those slacks are very cheap.")
    s.say("Say those slacks aren't very expensive.", "嗰 條 褲 唔係 幾 貴 。", "Those slacks aren't very expensive.")
    s.say("Say that fish is quite cheap.", "嗰 條 魚 幾 平 。", "That fish is quite cheap.")
    s.say("Say this sweater is quite small.", "呢 件 " + LAAN + " 幾 細 。", "This sweater is quite small.")
    s.character("新")
    s.character("貴")
    out.append(s)

    # ---- Session 6: do you think it's pretty? (Drills 2, 3, 5, 6, 7, 10, 11) ------------------------
    s = Session(c, 8, 6, "Do you think it fits?",
                "Ask someone's opinion with 你話…?, and describe fit, width and taste.",
                ["Ask 'do you think it's pretty?'", "Say it fits well, is too narrow, or tastes good."],
                ["你話 + choice question = 'do you think…?'", "好食 / 好飲 'tasty'; 啱着 'fits well'."])
    s.explain("Opinions: does it fit, is it pretty, is it tasty?", "Opinions: does it fit, is it pretty, is it tasty?")
    s.explain(*WORDS_FIRST)
    s.word("話", "It means say. In a question: do you think?")
    s.build("你 話 靚 唔 靚 呀 ？", "Do you think it's pretty?")
    s.word("啱", "It means right, or correct. It is also the first half of fits well.")
    s.word("啱着", "It means it fits well.")
    s.build("呢 件 " + LAAN + " 好|hou2 啱着 。", "This sweater fits very well.")
    s.word("闊", "It means wide.")
    s.word("窄", "It means narrow.")
    s.build("呢 件 " + LAAN + " 好|hou2 窄 。", "This sweater is very narrow.")
    s.word("好食", "It means tasty, for food.")
    s.word("好飲", "It means tasty, for drinks.")
    s.build("啲 啤酒 好|hou2 好飲 。", "The beer is very good.")
    s.build("你 話 好|hou2 唔 好食 呀 ？", "Do you think it's tasty?")
    s.word("長衫", "It means a cheongsam: a long Chinese dress with a high collar.")
    s.word("短褲", "It means shorts.")
    s.build("佢 唔 鍾意 着 短褲 。", "She doesn't like to wear shorts.")
    s.build("佢 唔 鍾意 着 長衫 。", "She doesn't like to wear cheongsams.")
    s.build("佢 件 雨褸 靚 唔 靚 呀 ？", "Is her raincoat pretty?")
    s.explain("你話…? 'you say…?' asks for an opinion: 你話靚唔靚呀? 'do you think it's pretty?' "
              "好 + verb makes a 'good to…' adjective: 好食 'good to eat', 好飲 'good to drink'.",
              "You say, with a choice question, asks for an opinion: do you think it is pretty?",
              "Good, plus eat or drink, means tasty.")
    s.listen("你 話 靚 唔 靚 呀 ？", "Do you think it's pretty?")
    s.explain(*ROLE)
    s.say("Ask a friend if she thinks it is expensive.", "你 話 貴 唔 貴 呀 ？", "Do you think it's expensive?")
    s.say("Ask if she thinks it fits.", "你 話 啱 唔 啱着 呀 ？", "Do you think it fits?")
    s.say("Say this orange is both expensive and not tasty.", "呢 個 橙 又 貴 又 唔 好食 。",
          "This orange is both expensive and not tasty.")
    s.say("Say this skirt is both wide and big.", "呢 條 裙 又 闊 又 大 。", "This skirt is both wide and big.")
    s.character("話")
    out.append(s)

    # ---- Session 7: sold out; British or American? (Drills 8, 9, 13-16; Say It) --------------------
    s = Session(c, 8, 7, "Sold out",
                "Handle 'sold out', offer an alternative, and run the whole conversation in a clothes shop.",
                ["Say 'sorry, they're all sold out; would … be all right?'", "Ask for a bigger, cheaper or smaller one."],
                ["Adjective + 嘅 stands for the noun: 美國嘅 'American ones'.",
                 "冇呀 'no, we don't'; 冇嘞 'not any more'."])
    s.explain("In the shop: sold out, other kinds, and bigger or cheaper ones.",
              "In the shop: sold out, other kinds, and bigger or cheaper ones.")
    s.explain(*WORDS_FIRST)
    s.word("英國", "It means Britain, or British.")
    s.word("美國", "It means America, or American.")
    s.build("有 冇 英國 鞋 賣 呀 ？", "Do you have English shoes for sale?")
    s.build("對唔住 ， 賣 晒 嘞 。 美國 嘅 好唔好 呀 ？", "I'm sorry, they're all sold out. Would American ones be all right?")
    s.build("你 有 冇 十 蚊 呀 ？", "Do you have ten dollars?")
    s.build("有 。 你 要 啊 ！", "Yes I do. You want it, huh.")
    s.build("冇 呀 。 對唔住 嘞 。", "No, I don't. I'm sorry.")
    s.explain("冇呀 is a simple 'no, there isn't any'; 冇嘞 means 'not any more': there used to be some.",
              "Not have, with the plain particle, is a simple no. With the lively particle it means: not any more.")
    s.build("呢 件 雨褸 細 啲 ， 有 冇 大 啲 嘅 呢|ne1 ？", "This raincoat is a bit small; do you have any larger ones?")
    s.build("畀 件 大 啲 嘅 我 啦 。", "Give me a larger one.")
    s.word("白色", "It means white, the colour.")
    s.build("我 愛 白色 嗰 件 。", "I want the white one.")
    s.listen("對唔住 ， 賣 晒 嘞 。 美國 嘅 好唔好 呀 ？", "I'm sorry, they're all sold out. Would American ones be all right?")
    s.explain("Say it in Cantonese (FSI section V). In a shop, the customer speaks first and the clerk responds.",
              "Say it in Cantonese. In a shop, the customer speaks first, and the clerk responds.")
    s.say("As the customer, say these shoes are pretty, and ask if they have size eight.",
          "呢 對 鞋 好|hou2 靚 ， 有 冇 八 號 賣 呀 ？", "These shoes are pretty. Do you have size eight?")
    s.say("As the clerk, say sorry, size eight is all sold out.", "對唔住 ， 八 號 賣 晒 嘞 。", "I'm sorry, size eight is all sold out.")
    s.say("As the customer, say you don't like the black ones: do they have white ones?",
          "我 唔 鍾意 黑色 嘅 ， 有 冇 白色 嘅 呀 ？", "I don't like the black ones. Do you have white ones?")
    s.say("As the clerk, say yes, and ask what size she wants.", "有 。 你 要 幾 號 呀 ？", "Yes. What size do you want?")
    s.say("As the customer, say these shoes are a bit expensive: any cheaper ones?",
          "呢 對 鞋 貴 啲 ， 有 冇 平 啲 嘅 呀 ？", "These shoes are a bit expensive. Do you have cheaper ones?")
    s.say("As the clerk, say yes, those are cheaper: does she like them?", "有 ， 嗰 啲 平 啲 ， 你 鍾 唔 鍾意 呀 ？",
          "Yes, those are cheaper. Do you like them?")
    s.say("As the clerk, say this one is fifteen dollars and that one fifteen fifty: which one does she want?",
          "呢 條 十 五 蚊 ， 嗰 條 十 五 個 半 ， 你 愛 邊 條 呀 ？",
          "This one is $15 and that one is $15.50. Which one do you want?")
    s.character("英國")
    out.append(s)
    return out
