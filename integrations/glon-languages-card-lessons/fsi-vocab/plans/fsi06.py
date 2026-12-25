"""FSI Cantonese Basic Course, Volume 1 (1970), Lesson 6: shopping (pp. 127-151).

A customer buys a shirt in a department store: asking the price, comparing
'this one' and 'those two', and saying how many. The grammar is measures
(classifiers: 件 條 對 枝 把 個 位), numbers 20-99, 呢/嗰 + measure, 畀 X 我,
係唔係 choice questions and 啫 'only'.
Source sections: Basic Conversation (Buildup + Recapitulation), Pronunciation
(not converted: at/aat drills are tape exercises), Notes 1-12, Drills 1-15,
Conversations for Listening (tape only), Say It in Cantonese.

Characters and Jyutping are this conversion's; the FSI text is in Yale
romanisation only. Source-era or uncertain forms are noted in WORDS and
listed for the tutor in docs/design/GL-LANG-CANTONESE-FSI-VOCAB.md.
"""
CHAPTER = 6
UNIT = {
    "mainUnitId": "main-1", "number": 6, "title": "FSI 6 — Shopping for clothes",
    "level": "foundation", "sourceCourse": "FSI Cantonese Basic Course, Volume 1 (1970)",
    "sourceLessonNumber": 6, "sourcePages": "127-151",
    "description": ("Vocabulary-first conversion of FSI Lesson 6: buying clothes, asking prices, numbers 20-99 "
                    "and measure words. Covers the Basic Conversation, Notes 1-12, Drills 1-15 and Say It in "
                    "Cantonese."),
}

WORDS = {
    "售貨員": ("sau6 fo3 jyun4", "sales clerk", "noun", "FSI sauhfoyùhn."),
    "顧客": ("gu3 haak3", "customer", "noun", "FSI guhaak: 'restricted use' (role label)."),
    "買": ("maai5", "buy", "verb"),
    "恤衫": ("seot1 saam1", "shirt", "noun"),
    "件": ("gin6", "measure word for clothes (shirts, coats)", "classifier"),
    "想": ("soeng2", "want to; would like to", "verb"),
    "錢": ("cin2", "money", "noun"),
    "幾多": ("gei2 do1", "how much; how many", "pronoun"),
    "呢": ("ni1", "this (before a measure word)", "determiner"),
    "蚊": ("man1", "dollar", "classifier"),
    "廿": ("jaa6", "twenty (short form, before a unit digit)", "number",
           "FSI yah-, the contracted 二十. 廿四 = 24."),
    "嗰": ("go2", "that (before a measure word)", "determiner"),
    "兩": ("loeng5", "two (of something, before a measure word)", "number"),
    "啫": ("ze1", "particle: only, just (playing it down)", "particle", "FSI jē."),
    "畀": ("bei2", "give", "verb", "Also written 俾."),
    "夠": ("gau3", "enough", "adjective"),
    "咁|gam2": ("gam2", "well then; in that case", "conjunction",
               "FSI gám, at the start of a sentence; not 咁 gam3 'so'."),
    "褲": ("fu3", "trousers", "noun"),
    "條": ("tiu4", "measure word for long, narrow things (trousers, ties, skirts)", "classifier"),
    "呔": ("taai1", "tie (necktie)", "noun", "FSI tāai; also 領呔 leng5 taai1."),
    "雨褸": ("jyu5 lau1", "raincoat", "noun", "FSI yúhlāu."),
    "襪": ("mat6", "socks", "noun", "FSI maht."),
    "對": ("deoi3", "pair (shoes, socks, chopsticks)", "classifier"),
    "鞋": ("haai4", "shoes", "noun"),
    "筆": ("bat1", "pen; pencil (writing implement)", "noun"),
    "枝": ("zi1", "measure word for pens, pencils and bottles", "classifier"),
    "鉛筆": ("jyun4 bat1", "pencil", "noun", "FSI yùhnbāt: 鉛 is read jyun4 in this word."),
    "原子筆": ("jyun4 zi2 bat1", "ballpoint pen", "noun", "FSI yùhnjíbāt."),
    "遮": ("ze1", "umbrella", "noun"),
    "把": ("baa2", "measure word for things with handles (umbrellas)", "classifier"),
    "鐘": ("zung1", "clock", "noun"),
    "裙": ("kwan4", "skirt", "noun"),
    "底裙": ("dai2 kwan4", "slip; petticoat", "noun"),
    "底褲": ("dai2 fu3", "underpants", "noun"),
    "錶": ("biu1", "watch", "noun",
           "FSI counts it with 個 (go bīu); present-day Hong Kong speech usually says 隻錶. Kept as in FSI."),
    "位": ("wai2", "polite measure word for people", "classifier"),
    "人": ("jan4", "person", "noun"),
    "英國人": ("jing1 gwok3 jan4", "an English person; a Briton", "noun"),
    "唔知": ("m4 zi1", "don't know; (with a question particle at the end) I wonder", "verb"),
}

WORDS_FIRST = ("New words first: listen, repeat, then say each word from its meaning.",
               "First the new words. Listen and repeat, then say each word from its meaning.")
ROLE = ("Role-play. Say each turn aloud in Cantonese, then reveal the answer to check.",)


def sessions(c, Session):
    out = []

    # ---- Session 1: may I help you? (BC 1-7; Notes 2a, 5, 8, 10) ----------------------------
    s = Session(c, 6, 1, "How much is this shirt?",
                "Say what you want to buy, and ask and answer how much something costs.",
                ["Say that you want to buy a shirt.", "Ask how much this one is, and give a price in dollars."],
                ["Put a measure word between 呢 (this) and a noun: 呢件.",
                 "Use 件 alone before a noun to mean 'a': 買件恤衫."])
    s.explain("FSI Lesson 6. A customer is shopping for a shirt in a department store. Today: 'May I help you?' "
              "and 'How much is this one?'",
              "Lesson six. A customer is shopping for a shirt in a department store. "
              "In this session: may I help you, and how much is this one?")
    s.explain(*WORDS_FIRST)
    s.word("售貨員", "It means a sales clerk.")
    s.word("顧客", "It means a customer.")
    s.word("買", "It means buy.")
    s.review("咩嘢")
    s.build("買 咩嘢 呀 ？", "Buy what? (May I help you?)",
            "Build what the sales clerk says. Literally: buy what? It means: may I help you?")
    s.word("恤衫", "It means a shirt.")
    s.word("件", "It is the measure word for clothes, such as shirts and coats.")
    s.word("想", "It means want to, or would like to.")
    s.build("我 想 買 件 恤衫 。", "I'd like to buy a shirt.")
    s.explain("Measure words: Cantonese puts a measure word between a number, or 呢 'this', and a noun. "
              "件 is the measure for shirts. 買件恤衫 'buy a shirt': a measure with no number means one.",
              "A note on measure words. Cantonese puts a measure word between a number and a noun. "
              "This one is the measure word for shirts and coats.",
              "Used without a number, it means one: buy a shirt.")
    s.word("錢", "It means money.")
    s.word("幾多", "It means how much, or how many.")
    s.build("幾多 錢 呀 ？", "How much is it?")
    s.word("呢", "It means this. It goes before a measure word.")
    s.build("呢 件 幾多 錢 呀 ？", "How much is this one?")
    s.word("蚊", "It means dollar.")
    s.word("廿", "It is twenty, in its short form before a unit: twenty four.")
    s.build("呢 件 廿 四 蚊 。", "This one is twenty-four dollars.")
    s.explain("呢件 'this one': 呢 needs a measure after it, never the noun alone. A price needs no verb: "
              "呢件廿四蚊 'this one (is) $24'.",
              "This, always with a measure word after it: this one. A price needs no verb: this one, twenty four dollars.")
    s.listen("呢 件 幾多 錢 呀 ？", "How much is this one?")
    s.listen("我 想 買 件 恤衫 。", "I'd like to buy a shirt.")
    s.explain(*ROLE)
    s.say("You are the sales clerk. Ask the customer what she would like.", "買 咩嘢 呀 ？", "May I help you?")
    s.say("You are the customer. Say you would like to buy a shirt.", "我 想 買 件 恤衫 。", "I'd like to buy a shirt.")
    s.say("Point at a shirt and ask how much this one is.", "呢 件 幾多 錢 呀 ？", "How much is this one?")
    s.say("As the clerk, say this one is twenty four dollars.", "呢 件 廿 四 蚊 。", "This one is $24.")
    s.character("買")
    s.character("錢")
    out.append(s)

    # ---- Session 2: those two; only twenty dollars each (BC 8-16; Notes 6, 9) ------------
    s = Session(c, 6, 2, "Only twenty dollars each",
                "Compare 'this one' with 'those two', ask whether they cost the same, and say how many you want.",
                ["Ask whether those two are also $24 each.", "Say 'give me this one' and 'one is enough'."],
                ["Use 嗰 (that) with a number and a measure: 嗰兩件.", "Ask a 係唔係 choice question.",
                 "Put the thing before the person after 畀: 畀呢件我."])
    s.explain("The customer points at two other shirts. Are they $24 too? No, only $20 each.",
              "The customer points at two other shirts and asks if they cost the same.")
    s.explain(*WORDS_FIRST)
    s.word("嗰", "It means that. Like this, it goes before a measure word.")
    s.word("兩", "It means two, when you count things: two shirts.")
    s.review("都")
    s.build("嗰 兩 件 都 係 廿 四 蚊 。", "Those two are $24 too.")
    s.build("嗰 兩 件 係 唔係 都 係 廿 四 蚊 件 呀 ？", "Are those two also $24 each?",
            "Build the customer's question: are those two also twenty four dollars each?")
    s.explain("係唔係 'is it or isn't it' makes a choice question. 廿四蚊件 '$24 a piece': the measure after a "
              "price means each. 兩 is 'two' before a measure; 二 is the number two in counting and in 二十.",
              "Is, not is, makes a question that asks yes or no.",
              "A measure word after a price means each: twenty four dollars apiece.")
    s.word("啫", "It is a particle meaning only, or just. It plays the amount down.")
    s.build("唔係 ， 廿 蚊 件 啫 。", "No, only $20 each.")
    s.word("畀", "It means give.")
    s.build("好|hou2 ， 畀 呢 件 我 啦 。", "OK, give me this one.")
    s.explain("Word order with 畀 'give': verb, then the thing, then the person. 畀呢件我 'give this one (to) me'.",
              "With the verb give, the thing comes first and the person second: give this one, me.")
    s.build("要 幾多 件 呀 ？", "How many do you want?")
    s.word("夠", "It means enough.")
    s.build("一 件 夠 嘞 。", "One is enough.")
    s.word("咁|gam2", "At the start of a sentence it means: well then.")
    s.build("咁|gam2 ， 你 買 唔 買 嗰 兩 件 呀 ？", "Well then, are you going to buy those two?")
    s.build("唔 買 嘞 。", "No, not now, thanks.")
    s.listen("一 件 夠 嘞 。", "One is enough.")
    s.explain(*ROLE)
    s.say("You are the customer. Ask if those two are also twenty four dollars each.",
          "嗰 兩 件 係 唔係 都 係 廿 四 蚊 件 呀 ？", "Are those two also $24 each?")
    s.say("As the clerk, say no, only twenty dollars each.", "唔係 ， 廿 蚊 件 啫 。", "No, only $20 each.")
    s.say("As the customer, say: OK, give me this one.", "好|hou2 ， 畀 呢 件 我 啦 。", "OK, give me this one.")
    s.say("As the clerk, ask how many she wants.", "要 幾多 件 呀 ？", "How many do you want?")
    s.say("As the customer, say one is enough.", "一 件 夠 嘞 。", "One is enough.")
    s.say("As the clerk, ask: well then, are you buying those two?",
          "咁|gam2 ， 你 買 唔 買 嗰 兩 件 呀 ？", "Well then, are you going to buy those two?")
    s.say("As the customer, decline: not now, thanks.", "唔 買 嘞 。", "No, not now, thanks.")
    s.character("兩")
    s.character("夠")
    out.append(s)

    # ---- Session 3: numbers 20-99; trousers and ties (Note 1; Drills 1.2, 6) ---------------
    s = Session(c, 6, 3, "Twenty to ninety-nine",
                "Count from twenty to ninety-nine and price trousers and ties.",
                ["Say any number from 20 to 99.", "Say what a pair of trousers or a tie costs."],
                ["Tens multiply: 三十 'three tens'; then add the unit: 三十五.",
                 "Use 條 for long, narrow things: 一條褲, 一條呔."])
    s.explain("Numbers 20 to 99 multiply and add: 二十 'two tens' = 20, 三十五 'three tens five' = 35. "
              "In 21-29 people often say 廿 for 二十: 廿四 = 24.",
              "Numbers from twenty to ninety nine. The tens multiply: two tens is twenty, three tens is thirty.",
              "Then add the unit: three tens five is thirty five. From twenty one to twenty nine, "
              "people often use the short form of twenty.")
    s.review("十")
    s.build("二 十", "20 (two tens)", "Build the number twenty: two tens.")
    s.build("三 十 五", "35", "Build the number thirty five.")
    s.build("四 十 八", "48", "Build the number forty eight.")
    s.build("九 十 九", "99", "Build the number ninety nine.")
    s.build("廿 七", "27 (short form)", "Build twenty seven, with the short form of twenty.")
    s.explain("You will also hear shorter spoken forms of the tens, written the same way: 三十 said saa1 aa6, "
              "四十 said sei3 aa6. FSI drills them (Drill 6); here they are for listening only.",
              "In fast speech the tens are often shortened. They are written the same way, "
              "so learn the full forms first and listen out for the short ones.")
    s.explain(*WORDS_FIRST)
    s.word("褲", "It means trousers.")
    s.word("條", "It is the measure word for long, narrow things, such as trousers, ties and skirts.")
    s.word("呔", "It means a tie, as in a necktie.")
    s.word("雨褸", "It means a raincoat.")
    s.build("買 條 褲 。", "Buy a pair of trousers.")
    s.build("買 兩 條 褲 。", "Buy two pairs of trousers.")
    s.build("呢 條 褲 三 十 五 蚊 。", "These trousers are $35.")
    s.build("嗰 條 呔 四 十 八 蚊 。", "That tie is $48.")
    s.build("呢 件 雨褸 九 十 九 蚊 。", "This raincoat is $99.")
    s.listen("買 兩 條 褲 。", "Buy two pairs of trousers.")
    s.explain(*ROLE)
    s.say("Say that this pair of trousers is twenty seven dollars.", "呢 條 褲 廿 七 蚊 。", "These trousers are $27.")
    s.say("Say that this tie is sixty five dollars.", "呢 條 呔 六 十 五 蚊 。", "This tie is $65.")
    s.say("Say that that raincoat is fifty one dollars.", "嗰 件 雨褸 五 十 一 蚊 。", "That raincoat is $51.")
    s.say("Ask how much this tie is.", "呢 條 呔 幾多 錢 呀 ？", "How much is this tie?")
    s.character("褲")
    s.character("條")
    out.append(s)

    # ---- Session 4: socks, shoes, pens and umbrellas (Drills 1.3-1.5, 1.8, 2) ------------------
    s = Session(c, 6, 4, "Socks, pens and umbrellas",
                "Use the measure words for pairs, pens and umbrellas, and ask what something costs with 要.",
                ["Buy a pair of socks, a pencil, a clock or an umbrella.",
                 "Ask the asking price with 要幾多錢."],
                ["對 for pairs, 枝 for pens and bottles, 把 for things with handles, 個 for most other things.",
                 "要 + amount = it costs (the asking price)."])
    s.explain("Each kind of thing has its own measure word. Today: pairs, pens, umbrellas and clocks.",
              "Each kind of thing has its own measure word. In this session: pairs, pens, umbrellas and clocks.")
    s.explain(*WORDS_FIRST)
    s.word("襪", "It means socks.")
    s.word("對", "It means a pair, as in a pair of shoes or socks.")
    s.word("鞋", "It means shoes.")
    s.build("買 對 襪 。", "Buy a pair of socks.")
    s.build("唔使 買 三 對 襪 嘞 。", "You don't need to buy three pairs of socks now.")
    s.word("筆", "It means a pen, or a pencil: anything to write with.")
    s.word("枝", "It is the measure word for pens, pencils and bottles.")
    s.word("鉛筆", "It means a pencil.")
    s.build("想 唔 想 買 枝 鉛筆 呀 ？", "Would you like to buy a pencil?")
    s.word("鐘", "It means a clock.")
    s.build("我 想 買 兩 個 鐘 。", "I'd like to buy two clocks.")
    s.word("遮", "It means an umbrella.")
    s.word("把", "It is the measure word for things with handles, such as umbrellas.")
    s.build("呢 把 遮 幾多 錢 呀 ？", "How much is this umbrella?")
    s.build("呢 把 遮 要 幾多 錢 呀 ？", "How much are you asking for this umbrella?")
    s.explain("要 + amount gives the asking price: 呢把遮要幾多錢呀? 'How much do you want for this umbrella?' "
              "想唔想 'want or not' is a choice question, like 係唔係.",
              "Want, plus an amount, is the asking price: how much do you want for this umbrella?")
    s.build("嗰 對 鞋 廿 五 蚊 。", "That pair of shoes is $25.")
    s.listen("我 想 買 兩 個 鐘 。", "I'd like to buy two clocks.")
    s.explain(*ROLE)
    s.say("Ask a friend if she would like to buy a pencil.", "想 唔 想 買 枝 鉛筆 呀 ？", "Would you like to buy a pencil?")
    s.say("Tell her she doesn't need to buy three pairs of socks now.",
          "唔使 買 三 對 襪 嘞 。", "You don't need to buy three pairs of socks now.")
    s.say("Ask the shop how much they want for this umbrella.", "呢 把 遮 要 幾多 錢 呀 ？",
          "How much are you asking for this umbrella?")
    s.say("Say that pair of shoes is twenty five dollars.", "嗰 對 鞋 廿 五 蚊 。", "That pair of shoes is $25.")
    s.character("鞋")
    s.character("筆")
    out.append(s)

    # ---- Session 5: that lady; I wonder how much (Drills 1.6-1.7, 5; Note 12) -----------------
    s = Session(c, 6, 5, "I wonder how much it is",
                "Talk about other shoppers politely and ask a price indirectly with 唔知…呀.",
                ["Say who wants to buy what.", "Ask politely: I wonder how much this is?"],
                ["Use 位 as the polite measure for people: 嗰位小姐.",
                 "唔知…呀? turns 'I don't know' into a polite question."])
    s.explain("Who is shopping? A lady, a gentleman, an English customer. And a polite way to ask a price.",
              "In this session: other shoppers, and a polite way to ask a price.")
    s.explain(*WORDS_FIRST)
    s.word("裙", "It means a skirt.")
    s.word("底裙", "It means a slip, or petticoat.")
    s.build("我 想 買 兩 條 底裙 。", "I'd like to buy two slips.")
    s.word("位", "It is the polite measure word for people.")
    s.build("我 唔 識 嗰 位 小姐 。", "I don't know that lady.")
    s.word("人", "It means a person.")
    s.build("嗰 個 人 想 買 件 雨褸 。", "That man wants to buy a raincoat.")
    s.word("英國人", "It means an English person, or a Briton.")
    s.build("嗰 個 英國人 想 買 對 襪 。", "That English person wants to buy a pair of socks.")
    s.build("嗰 位 先生 想 買 條 褲 。", "That gentleman wants to buy a pair of trousers.")
    s.explain("位 is the polite measure for people: 嗰位小姐 'that lady', 嗰位先生 'that gentleman'. "
              "個 is the plain one: 嗰個人 'that person'.",
              "This is the polite measure word for people: that lady, that gentleman. The plain one is the general measure word.")
    s.word("唔知", "It means I don't know.")
    s.build("我 唔知 呢 把 遮 要 幾多 錢 。", "I don't know how much this umbrella is.")
    s.build("我 唔知 呢 把 遮 要 幾多 錢 呀 ？", "I wonder how much this umbrella is?",
            "Build the polite question: I wonder how much this umbrella is?")
    s.explain("唔知 + question word + 呀? is a polite, indirect question: 'I wonder how much...?' "
              "The person you ask is expected to tell you.",
              "I don't know, with a question word and the particle at the end, makes a polite question: I wonder how much it is?")
    s.listen("我 唔 識 嗰 位 小姐 。", "I don't know that lady.")
    s.explain(*ROLE)
    s.say("Say that the lady wants to buy a skirt.", "嗰 位 小姐 想 買 條 裙 。", "That lady wants to buy a skirt.")
    s.say("Say that the gentleman wants to buy a pair of socks.", "嗰 位 先生 想 買 對 襪 。",
          "That gentleman wants to buy a pair of socks.")
    s.say("Ask politely: I wonder how much this umbrella is?", "我 唔知 呢 把 遮 要 幾多 錢 呀 ？",
          "I wonder how much this umbrella is?")
    s.character("人")
    s.character("位")
    out.append(s)

    # ---- Session 6: is it thirteen dollars? (Drills 2, 3, 4, 7, 8, 10) --------------------------
    s = Session(c, 6, 6, "Is it thirteen dollars?",
                "Ask whether something costs a given price, compare this one with that one, and supply measure words.",
                ["Ask a 係唔係 question about a price.", "Say 'that one is also...' and 'this one is only...'."],
                ["係唔係 + price + 呀? checks a price.", "Remember the measure word: 佢買條褲, 佢買對鞋."])
    s.explain("Prices again: checking a price, 'that one too', and 'this one is only...'.",
              "In this session: checking a price, that one too, and this one is only.")
    s.explain(*WORDS_FIRST)
    s.word("原子筆", "It means a ballpoint pen.")
    s.word("錶", "It means a watch.")
    s.word("底褲", "It means underpants.")
    s.build("呢 件 恤衫 係 唔係 十 三 蚊 呀 ？", "Is this shirt $13?")
    s.build("嗰 枝 原子筆 係 唔係 一 蚊 呀 ？", "Is that ballpoint pen $1?")
    s.build("呢 個 錶 五 十 九 蚊 。", "This watch is $59.")
    s.build("嗰 件 都 係 十 一 蚊 。", "That one is $11 too.")
    s.build("呢 條 八 蚊 啫 。", "This pair is only $8.")
    s.build("咁|gam2 ， 嗰 把 係 唔係 都 係 十 八 蚊 呀 ？", "Well, is that one $18 too?")
    s.explain("A price can stand without a verb (呢件十一蚊), or with 係 (呢件係十一蚊). "
              "The measure word can stand for the noun: 嗰件 'that one (shirt)', 呢條 'this pair (of trousers)'.",
              "A price can stand without a verb, or with is. And the measure word can stand for the noun: that one, this pair.")
    s.explain("Supply the measure word. FSI Drill 10: 'She is buying...' Each noun takes its own measure.",
              "Now supply the right measure word for each thing she buys.")
    s.say("Say she is buying a pair of trousers.", "佢 買 條 褲 。", "She's buying a pair of trousers.")
    s.say("Say she is buying a pair of shoes.", "佢 買 對 鞋 。", "She's buying a pair of shoes.")
    s.say("Say she is buying an umbrella.", "佢 買 把 遮 。", "She's buying an umbrella.")
    s.say("Say she is buying a raincoat.", "佢 買 件 雨褸 。", "She's buying a raincoat.")
    s.say("Say she is buying a pencil.", "佢 買 枝 鉛筆 。", "She's buying a pencil.")
    s.say("Say she is buying a bottle of beer.", "佢 買 枝 啤酒 。", "She's buying a bottle of beer.")
    s.say("Say she is buying a clock.", "佢 買 個 鐘 。", "She's buying a clock.")
    s.listen("呢 條 八 蚊 啫 。", "This pair is only $8.")
    s.character("對")
    s.character("枝")
    out.append(s)

    # ---- Session 7: how many do you want? (Drills 9, 11-15; Say It in Cantonese) -----------------
    s = Session(c, 6, 7, "How many do you want?",
                "Ask and answer how many, say whether one is enough, and run the whole shopping conversation.",
                ["Ask how many someone wants and answer with a measure word.",
                 "Say 'one is not enough, please give me two'."],
                ["幾多 + measure: 幾多條? 'how many?'", "夠唔夠? 'is it enough?'"])
    s.explain("Putting it together: how many, enough or not enough, and the whole conversation.",
              "Putting it all together: how many, enough or not, and the whole shopping conversation.")
    s.review("夠")
    s.build("你 買 幾多 條 呀 ？", "How many are you going to buy?")
    s.build("我 買 兩 條 。", "I'll buy two.")
    s.build("畀 呢 兩 條 呔 我 啦 。", "Give me these two ties.")
    s.build("你 買 唔 買 呢 對 鞋 呀 ？", "Are you going to get this pair of shoes?")
    s.build("好|hou2 ， 畀 呢 對 我 啦 。", "OK, give me this pair.")
    s.build("唔使 買 六 件 恤衫 ， 三 件 夠 嘞 。", "You needn't buy six shirts; three is enough.")
    s.build("唔係 ， 三 件 唔 夠 ， 要 買 六 件 。", "No, three isn't enough; I need to get six.")
    s.build("一 把 遮 夠 唔 夠 呀 ？", "Is one umbrella enough?")
    s.build("一 把 唔 夠 ， 唔該 你 畀 兩 把 我 啦 。", "One isn't enough. Please give me two.")
    s.explain("夠唔夠? 'enough or not?' Answer 夠嘞 'that's enough' or 唔夠 'not enough'. "
              "唔該你畀兩把我啦 'please give me two': 唔該 + 你 makes a polite request.",
              "Enough, not enough, asks if it is enough. Please, with you, makes a polite request.")
    s.listen("一 把 遮 夠 唔 夠 呀 ？", "Is one umbrella enough?")
    s.listen("你 買 幾多 條 呀 ？", "How many are you going to buy?")
    s.explain("Say it in Cantonese (FSI section V). You ask your neighbour; then give his replies.",
              "Say it in Cantonese. You ask your neighbour about his shopping, then give his replies.")
    s.say("Ask your neighbour what he wants to buy.", "你 想 買 咩嘢 呀 ？", "What do you want to buy?")
    s.say("He replies that he wants to buy a tie.", "我 想 買 條 呔 。", "I want to buy a tie.")
    s.say("Ask how many ties he wants.", "你 想 買 幾多 條 呀 ？", "How many do you want to buy?")
    s.say("He replies that he wants two ties.", "我 想 買 兩 條 。", "I want to buy two.")
    s.say("Ask how much these shoes cost.", "呢 對 鞋 幾多 錢 呀 ？", "How much are these shoes?")
    s.say("They are sixty dollars a pair.", "六 十 蚊 一 對 。", "$60 a pair.")
    s.say("Ask whether three pairs of socks are enough.", "三 對 襪 夠 唔 夠 呀 ？", "Are three pairs of socks enough?")
    s.say("He doesn't need three; two pairs are enough.", "唔使 三 對 ， 兩 對 夠 嘞 。",
          "I don't need three; two pairs are enough.")
    s.say("Ask who that gentleman is.", "嗰 位 先生 係 邊個 呀 ？", "Who is that gentleman?")
    s.say("He says he doesn't know.", "我 唔知 。", "I don't know.")
    s.character("遮")
    out.append(s)
    return out
