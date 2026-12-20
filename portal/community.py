"""Groups a student can join while waiting for a counselor, the topics that lead to them, and a short note for each
topic about what to do in the meantime.

The campus groups belong to the invented demo campus. The national groups, lines and notes are real organizations
and official pages whose names, links and numbers were checked in December 2026. Lists like this go stale: while it
was being checked, the national problem gambling helpline moved to a new number (January 2026) and a well known peer
grief network closed (May 2026). Check every entry again at least once a year, and have a clinician read the notes
before the portal is used for real.
"""
from . import matcher, scoring

# ---- keywords -----------------------------------------------------------------------------------------------
# A tuple is a pair: one of the first phrases, then one of the second phrases a few words later (see matcher.py).
PRESSURE_HEADS = [
    "told me to", "telling me to", "tells me to", "want me to", "wants me to", "wanted me to", "pressuring me to",
    "pressured me to", "pressure me to", "pressures me to", "forcing me to", "forced me to", "force me to",
    "forces me to", "encouraging me to", "encouraged me to", "encourage me to", "encourages me to",
    "grooming me to", "groomed me to", "groomed to", "recruiting me to", "trying to get me to", "pushing me to",
    "pushed me to", "push me to", "making me", "made me", "convincing me to", "convinced me to", "asking me to",
    "asked me to", "dared me to", "daring me to"]
PRESSURE_TAILS = [
    "hurt someone", "hurt somebody", "hurt people", "hurt him", "hurt her", "hurt them", "hurt others",
    "harm others", "harm someone", "harm people", "kill someone", "kill somebody", "kill people", "kill him",
    "kill her", "kill them", "attack someone", "attack people", "shoot someone", "shoot people", "shoot up",
    "stab someone", "beat someone up", "beat him up", "beat her up", "jump someone", "steal", "shoplift", "rob",
    "sell drugs", "selling drugs", "deal drugs", "dealing drugs", "carry drugs", "carrying drugs", "move drugs",
    "hold drugs", "commit a crime", "commit crimes", "break the law", "do illegal things", "do something illegal",
    "join a gang", "join their gang", "launder money", "scam people", "sell my body", "sell myself",
    "have sex for money", "set a fire", "make a bomb", "bring a gun", "bring a weapon", "threaten someone"]
NOT_HARM = [
    "steal the show", "steal a glance", "steal my heart", "steal a kiss", "steal my thunder", "shoot up in",
    "kill them with kindness", "kill time", "killing time", "kill it", "killing it", "kill my vibe", "kill my buzz",
    "kill my battery", "kill my phone", "kill my self", "hurt someones feelings", "hurt someone elses feelings",
    "hurt peoples feelings", "hurt his feelings", "hurt her feelings", "hurt their feelings", "hurt others feelings"]
PARTNERS = ["boyfriend", "girlfriend", "partner", "husband", "wife", "my ex", "=bf", "=gf"]
PARTNER_ACTS = [
    "hits me", "hit me", "slapped me", "slaps me", "shoved me", "choked me", "chokes me", "kicked me",
    "threatens me", "threatened me", "checks my phone", "reads my texts", "tracks my", "isolates me",
    "screams at me", "wont let me see my friends", "wont let me see my family", "doesnt let me see my friends",
    "doesnt let me see my family"]

TOPICS = {
    "crisis": ("Thoughts of suicide or self harm", [
        "suicide", "suicidal", "kill myself", "killing myself", "kill my self", "end my life", "ending my life",
        "take my life", "want to die", "wanna die", "better off dead", "end it all", "unalive", "unaliving",
        "self harm", "selfharm", "hurt myself", "hurting myself", "cut myself", "cutting myself", "overdose",
        "overdosing", "dont want to live", "dont want to be alive", "no reason to live"]),
    "depression": ("Low mood and depression", [
        "depressed", "depression", "depressive", "hopeless", "hopelessness", "worthless", "numb", "sad", "sadness",
        "crying", "unmotivated", "no motivation", "low mood", "feel empty", "feeling empty", "feeling down",
        "feel down"]),
    "anxiety": ("Worry, stress and panic", [
        "anxiety", "anxious", "panic", "panic attack", "panic attacks", "worried", "worry", "worrying", "nervous",
        "overwhelmed", "stressed", "stress", "on edge", "social anxiety", "overthinking"]),
    "loneliness": ("Loneliness", [
        "lonely", "loneliness", "isolated", "isolation", "homesick", "no friends", "feel alone", "feeling alone",
        "all alone"]),
    "grief": ("Grief and loss", [
        "grief", "grieving", "bereavement", "passed away", "funeral", "mourning", "mom died", "dad died",
        "mother died", "father died", "brother died", "sister died", "friend died", "grandma died", "grandpa died",
        "grandmother died", "grandfather died", "dog died", "cat died", "lost my mom", "lost my dad",
        "lost my mother", "lost my father", "lost my brother", "lost my sister", "lost my friend",
        "lost my best friend", "lost my grandma", "lost my grandpa"]),
    "substances": ("Alcohol or drug use in general", [
        "addiction", "addicted", "recovery", "sober", "sobriety", "relapse", "relapsed", "using again"]),
    "alcohol": ("Alcohol", [
        "alcohol", "alcoholic", "drinking", "drunk", "booze", "beer", "beers", "wine", "liquor", "vodka",
        "tequila", "whiskey", "binge drinking", "blackout", "blacked out", "hangover", "hungover"],
        ["drinking water", "drinking coffee", "drinking tea", "drinking enough"]),
    "cannabis": ("Cannabis", [
        "weed", "marijuana", "cannabis", "thc", "edibles", "dab", "dabs", "dabbing", "stoned", "delta 8"]),
    "nicotine": ("Nicotine and vaping", [
        "nicotine", "vape", "vapes", "vaping", "vaper", "juul", "elf bar", "cigarette", "cigarettes", "cigs",
        "smoking", "tobacco", "zyn", "nicotine pouches", "chewing tobacco"],
        ["smoking weed", "smoking pot", "smoking marijuana", "smoking cannabis", "smoking a joint"]),
    "drugs": ("Drugs and prescription medicines", [
        "drugs", "drug", "cocaine", "crack cocaine", "meth", "methamphetamine", "=heroin", "fentanyl", "opioid",
        "opioids", "opiates", "oxy", "oxycodone", "percocet", "vicodin", "xanax", "benzos", "adderall", "ritalin",
        "vyvanse", "klonopin", "ativan", "mdma", "ecstasy", "ketamine", "shrooms", "lsd", "kratom",
        "painkillers", "pain pills", "sleeping pills"],
        ["drug store", "drugstore", "sell drugs", "selling drugs", "deal drugs", "dealing drugs", "carry drugs",
         "carrying drugs", "move drugs", "hold drugs"]),
    # "gambles" is left to someone_gambles: "my dad gambles" is about the dad, and its groups are for family
    "gambling": ("Gambling and sports betting", [
        "gambling", "gamble", "gambler", "gamblers", "=betting", "bets", "sports betting", "sportsbook", "casino",
        "online casino", "poker", "slot machines", "parlay", "parlays", "draftkings", "fanduel", "lottery",
        "scratch offs", "scratchers"],
        ["=rambling", "=gambol", "=gamboling", "=gambles"]),
    "someone_gambles": ("Someone close to you gambles", [
        "dad gambles", "mom gambles", "father gambles", "mother gambles", "parent gambles", "parents gamble",
        "brother gambles", "sister gambles", "boyfriend gambles", "girlfriend gambles", "partner gambles",
        "husband gambles", "wife gambles", "roommate gambles"]),
    "prediction_markets": ("Prediction markets", [
        "kalshi", "polymarket", "predictit", "prediction market", "prediction markets", "event contract",
        "event contracts"]),
    "fantasy_sports": ("Fantasy sports", [
        "fantasy sports", "fantasy football", "fantasy basketball", "fantasy baseball", "fantasy hockey",
        "fantasy league", "fantasy leagues", "daily fantasy", "prizepicks", "prize picks", "underdog fantasy"]),
    "sweepstakes": ("Sweepstakes and social casinos", [
        "sweepstakes casino", "sweepstakes casinos", "sweeps casino", "sweeps casinos", "sweeps coins",
        "sweepstakes coins", "social casino", "social casinos", "chumba", "luckyland", "pulsz", "mcluck",
        "stake us", "wow vegas"]),
    "trading": ("Day trading and crypto", [
        "day trading", "daytrading", "day trader", "day trade", "day trades", "options trading", "trading options",
        "stock trading", "trading stocks", "meme stocks", "penny stocks", "margin trading", "leverage trading",
        "futures trading", "forex", "crypto", "cryptocurrency", "cryptocurrencies", "bitcoin", "ethereum",
        "dogecoin", "memecoin", "memecoins", "meme coins", "nft", "nfts", "robinhood", "webull", "coinbase",
        "binance"]),
    "gaming": ("Video games", [
        "gaming", "gamer", "video games", "video game", "videogames", "fortnite", "valorant", "minecraft", "roblox",
        "league of legends", "call of duty", "xbox", "playstation", "nintendo", "twitch", "genshin"]),
    "loot_boxes": ("Loot boxes and gacha", [
        "loot box", "loot boxes", "lootbox", "lootboxes", "gacha", "gacha games", "skin betting", "skins betting",
        "skin gambling", "skins gambling", "case opening", "opening cases", "cs2 cases", "csgo cases", "cs2 skins",
        "csgo skins", "ultimate team packs", "fifa packs", "fut packs", "player packs", "mystery box",
        "mystery boxes", "microtransactions", "in game purchases"],
        ["case opening hours"]),
    "dating_apps": ("Dating apps", [
        "dating app", "dating apps", "dating site", "dating sites", "online dating", "tinder", "bumble",
        "hinge app", "grindr", "okcupid", "eharmony"],
        ["bumble bee", "bumble bees"]),
    "social_media": ("Social media and phone use", [
        "social media", "instagram", "tiktok", "snapchat", "twitter", "reddit", "youtube", "doomscrolling",
        "doom scrolling", "scrolling", "screen time", "on my phone", "phone addiction", "addicted to my phone",
        "smartphone"]),
    "ai": ("AI chatbots", [
        "ai", "artificial intelligence", "chatgpt", "chat gpt", "gpt", "openai", "llm", "llms", "chatbot",
        "chatbots", "chat bot", "gemini", "copilot", "character ai", "replika", "ai girlfriend", "ai boyfriend",
        "ai companion"]),
    "shopping": ("Shopping, spending and debt", [
        "shopping", "shopaholic", "online shopping", "spending money", "overspending", "debt", "credit card",
        "credit cards", "amazon", "shein", "temu", "buying things", "impulse buying"]),
    "eating": ("Eating and body image", [
        "eating disorder", "binge eating", "binge eat", "food binge", "anorexia", "anorexic", "bulimia", "bulimic",
        "purging", "purge", "food addiction", "overeating", "body image", "starving myself", "not eating"]),
    "someone_close": ("Someone close to you drinks or uses drugs", [
        "dad drinks", "mom drinks", "father drinks", "mother drinks", "parent drinks", "parents drink",
        "boyfriend drinks", "girlfriend drinks", "partner drinks", "roommate drinks", "alcoholic dad",
        "alcoholic mom", "alcoholic father", "alcoholic mother", "alcoholic parent", "alcoholic parents",
        "dad uses drugs", "mom uses drugs", "brother uses drugs", "sister uses drugs", "boyfriend uses drugs",
        "girlfriend uses drugs", "partner uses drugs"]),
    # ---- sexual wellness ---------------------------------------------------------------------------------------
    "sti": ("STIs and herpes", [
        "=sti", "=stis", "=std", "=stds", "sexually transmitted", "sexual health", "herpes", "=hsv", "hsv1", "hsv2",
        "hsv 1", "hsv 2", "genital warts", "=hpv", "chlamydia", "gonorrhea", "gonorrhoea", "syphilis",
        "trichomoniasis", "std test", "sti test", "std testing", "sti testing", "get tested", "getting tested",
        "got tested", "burns when i pee", "burning when i pee", "doxy pep", "doxypep"],
        ["tested for covid", "tested for flu", "tested for strep", "tested for adhd", "tested for autism",
         "tested for dyslexia", "tested for allergies"]),
    "hiv_testing": ("HIV testing, PrEP and care", [
        "=hiv", "hiv test", "hiv testing", "hiv positive", "living with hiv", "hiv status", "on prep", "start prep",
        "starting prep", "get prep", "getting prep", "take prep", "taking prep", "prep for hiv", "hiv prep",
        "prep pill", "prep pills", "prep shot", "truvada", "descovy", "apretude", "yeztugo", "lenacapavir"],
        ["prep work", "prep time", "meal prep", "meal prepping", "test prep", "exam prep", "prep school",
         "prep course", "prep courses", "prep class", "prep cook", "mcat prep", "lsat prep", "gre prep",
         "gmat prep", "sat prep", "act prep", "interview prep"]),
    "hiv_exposure": ("Possible HIV exposure (PEP)", [
        "=pep", "post exposure", "postexposure", "exposed to hiv", "hiv exposure", "condom broke", "condom broken",
        "condom ripped", "condom tore", "condom came off", "broken condom", "broke the condom", "unprotected sex",
        "without a condom", "no condom", "didnt use a condom", "did not use a condom", "needle stick",
        "needlestick", "shared needles", "sharing needles", "shared a needle"],
        ["pep talk", "pep talks", "pep rally", "pep rallies", "pep band", "pep squad", "pep in my step", "doxy pep"]),
    "sexual_assault": ("Sexual assault and consent", [
        "=rape", "=raped", "raping", "rapist", "date rape", "sexually assaulted", "sexual assault", "molested",
        "molesting", "groped", "groping me", "touched me without", "unwanted touching", "forced me to have sex",
        "made me have sex", "pressured me into sex", "pressured into sex", "coerced into sex", "didnt consent",
        "did not consent", "never consented", "without my consent", "without consent", "non consensual",
        "nonconsensual", "drugged me", "roofied", "spiked my drink", "drink was spiked", "stealthing", "stealthed",
        "sexually harassed", "sexual harassment"]),
    "relationship_violence": ("Dating and relationship violence, including stalking", [
        "abusive relationship", "abusive boyfriend", "abusive girlfriend", "abusive partner", "abusive ex",
        "abusive husband", "abusive wife", "domestic violence", "dating violence", "intimate partner violence",
        "choked me", "strangled me", "stalking me", "stalks me", "stalked me", "being stalked", "my stalker",
        "a stalker", "tracking my location", "tracks my location", "tracking my phone", "put an airtag",
        "airtag on my", "follows me home", "following me home", "leaked my nudes", "revenge porn",
        "threatened to leak", "threatening to leak", "threatened to post", "threatening to post", "sextortion",
        "controlling boyfriend", "controlling girlfriend", "controlling partner", "afraid of my boyfriend",
        "afraid of my girlfriend", "afraid of my partner", "afraid of my ex", "scared of my boyfriend",
        "scared of my girlfriend", "scared of my partner", "scared of my ex", (PARTNERS, PARTNER_ACTS)]),
    # ---- risk to other people ----------------------------------------------------------------------------------
    "pressure_to_harm": ("Pressure to break the law or hurt someone", [
        "being groomed", "been groomed", "getting groomed", "groomed me", "grooming me", "groomed online",
        "radicalized", "radicalised", "radicalizing me", "being radicalized", "extremist group", "extremist groups",
        "extremists online", "hate group", "drug mule", "money mule", "being trafficked", "trafficking me",
        "trafficked me", "sex trafficking", "human trafficking", "labor trafficking", "forced to sell",
        "blackmailing me", "blackmail me", "illegal acts", "commit crimes for", "commit a crime for",
        "gang wants me", "join a gang", "join their gang", (PRESSURE_HEADS, PRESSURE_TAILS)],
        NOT_HARM),
    "harm_others": ("Thoughts of hurting someone else", [
        "hurt someone", "hurt somebody", "hurt people", "hurting someone", "hurting people", "hurt others",
        "hurting others", "harm someone", "harm others", "harming others", "harm people", "harming people",
        "kill someone", "kill somebody", "kill people", "killing someone", "killing people", "kill him", "kill her",
        "kill them", "kill my", "murder someone", "murder him", "murder her", "murder them", "murder people",
        "homicidal", "violent thoughts", "thoughts of violence", "urge to hurt", "urges to hurt", "shoot up the",
        "shoot up my", "shoot someone", "shoot people", "shooting people", "bring a gun to", "stab someone",
        "stab him", "stab her", "stab them", "beat him up", "beat her up", "beat them up", "beat someone up",
        "make them suffer", "make him suffer", "make her suffer", "want him dead", "want her dead",
        "want them dead"],
        NOT_HARM),
}
TOPIC_LABELS = {k: v[0] for k, v in TOPICS.items()}
_COMPILED = {k: (matcher.compile_keywords(v[1]), matcher.compile_keywords(v[2] if len(v) > 2 else []))
             for k, v in TOPICS.items()}

# How the topics are grouped on the community page. Every topic is in exactly one area.
AREAS = [
    ("Mood, stress and loss", ["depression", "anxiety", "loneliness", "grief", "eating"]),
    ("Alcohol, drugs and nicotine", ["substances", "alcohol", "cannabis", "nicotine", "drugs"]),
    ("Betting, trading and spending", ["gambling", "prediction_markets", "fantasy_sports", "sweepstakes", "trading",
                                       "shopping"]),
    ("Games, phones and AI", ["gaming", "loot_boxes", "social_media", "dating_apps", "ai"]),
    ("Sexual wellness", ["sti", "hiv_testing", "hiv_exposure", "sexual_assault", "relationship_violence"]),
    ("Someone close to you", ["someone_close", "someone_gambles"]),
    ("Safety", ["crisis", "pressure_to_harm", "harm_others"]),
]
AREA_OF = {t: area for area, topics in AREAS for t in topics}

# Which topic each answer of the check-in points to.
ADDICTION_TOPIC = {"alcohol": "alcohol", "nicotine": "nicotine", "cannabis": "cannabis", "drugs": "drugs",
                   "prescription": "drugs", "gambling": "gambling", "prediction_markets": "prediction_markets",
                   "fantasy_sports": "fantasy_sports", "sweepstakes": "sweepstakes", "trading": "trading",
                   "shopping": "shopping", "gaming": "gaming", "loot_boxes": "loot_boxes",
                   "social_media": "social_media", "dating_apps": "dating_apps"}
TAPS_TOPIC = {"tobacco": "nicotine", "alcohol": "alcohol", "drugs": "drugs", "prescription": "drugs"}
CONTEXT_TOPIC = {"recent_loss": "grief", "substance_change": "substances"}

SUBSTANCE_TOPICS = ["substances", "alcohol", "cannabis", "drugs", "nicotine"]
BETTING_TOPICS = ["gambling", "prediction_markets", "fantasy_sports", "sweepstakes", "trading"]
BEHAVIOR_TOPICS = BETTING_TOPICS + ["shopping", "gaming", "loot_boxes", "social_media", "dating_apps", "ai"]
SEXUAL_WELLNESS_TOPICS = ["sti", "hiv_testing", "hiv_exposure", "sexual_assault", "relationship_violence"]
RISK_TO_OTHERS = ["pressure_to_harm", "harm_others"]

GROUPS = [
    # ---- the invented demo campus ------------------------------------------------------------------------
    {"id": "dropin", "campus": True, "name": "Counseling Center drop-in hours",
     "what": "You can walk in without an appointment and talk with a counselor for about 20 minutes about anything.",
     "how": "Student Center, room 210, weekdays from 1 pm to 4 pm",
     "topics": ["depression", "anxiety", "loneliness", "grief", "eating", "someone_close", "someone_gambles"]
     + SUBSTANCE_TOPICS + BEHAVIOR_TOPICS + SEXUAL_WELLNESS_TOPICS + RISK_TO_OTHERS},
    {"id": "recovery_circle", "campus": True, "name": "Recovery Circle",
     "what": "This is the weekly meeting of the campus recovery community, for students in recovery and for students "
             "who think about cutting back. You do not have to stop anything to come.",
     "how": "Tuesdays at 6 pm, Wellness Center", "topics": SUBSTANCE_TOPICS},
    {"id": "screen_balance", "campus": True, "name": "Screen Balance group",
     "what": "A small group for students who want to spend less time on screens, from AI chatbots to betting apps. A "
             "counselor leads it, but the students do most of the talking.",
     "how": "Thursdays at 5 pm, Library room 3B, or online", "topics": BEHAVIOR_TOPICS},
    {"id": "grief_group", "campus": True, "name": "Grief and Loss group",
     "what": "There are six weekly meetings for students who lost someone close, and a counselor leads them.",
     "how": "Mondays at 4 pm, Counseling Center", "topics": ["grief"]},
    {"id": "calm_skills", "campus": True, "name": "Calm Skills workshop",
     "what": "Three sessions about handling worry and panic, with short exercises that you try between the sessions.",
     "how": "Wednesdays at 3 pm, online", "topics": ["anxiety"]},
    {"id": "evening_talk", "campus": True, "name": "Evening Talk",
     "what": "You can chat with a student therapist, who is a graduate trainee supervised by licensed staff, or with "
             "a professional therapist of the Counseling Center when an evening feels lonely or the week is hard. "
             "They can also book a regular appointment for you.",
     "how": "Every evening from 7 pm to 10 pm, chat in the student app", "topics": ["loneliness", "depression"]},
    {"id": "sexual_health_clinic", "campus": True, "name": "Student Health sexual health clinic",
     "what": "The clinic tests for STIs and HIV for free and confidentially, and it can start treatment, PrEP or PEP "
             "on the same day. Nobody there will judge you for asking.",
     "how": "Student Health Center, second floor, weekdays from 8 am to 6 pm, walk in or book online",
     "topics": ["sti", "hiv_testing", "hiv_exposure"]},
    {"id": "advocacy", "campus": True, "name": "Campus Advocacy Center",
     "what": "Confidential advocates help students after sexual assault, dating violence or stalking. They explain "
             "all your options, also medical care and whether to report it or not, and you decide what happens.",
     "how": "Student Center, room 120, weekdays, and a 24 hour line at (217) 555-0177",
     "topics": ["sexual_assault", "relationship_violence", "pressure_to_harm"]},

    # ---- national, real, checked December 2026 -------------------------------------------------------------
    {"id": "smart", "name": "SMART Recovery",
     "what": "These are free meetings for any addictive behavior. Trained facilitators lead them, there is no "
             "religious content, and there are Family & Friends groups too.",
     "how": "Online and in person", "topics": SUBSTANCE_TOPICS + BEHAVIOR_TOPICS + ["someone_close", "someone_gambles"],
     "links": [("Find a meeting", "https://meetings.smartrecovery.org/meetings/")]},
    {"id": "aa", "name": "Alcoholics Anonymous",
     "what": "Meetings of people who help each other stop drinking. The finder points you to the A.A. office for "
             "your area, which lists local and online meetings.",
     "how": "In person and online", "topics": ["alcohol"],
     "links": [("Find A.A. near you", "https://www.aa.org/find-aa"), ("Meeting Guide app", "https://www.aa.org/meeting-guide-app")]},
    {"id": "na", "name": "Narcotics Anonymous",
     "what": "These are meetings for people who want to stop using drugs.",
     "how": "In person and online", "topics": ["drugs"],
     "links": [("Find a meeting", "https://na.org/meetingsearch/"), ("Virtual meetings", "https://na.org/virtual/")]},
    {"id": "ma", "name": "Marijuana Anonymous",
     "what": "These are free meetings for people who want to stop using cannabis.",
     "how": "Online and by phone, in person in some areas", "topics": ["cannabis"],
     "links": [("Find a meeting", "https://marijuana-anonymous.org/find-a-meeting")]},
    {"id": "ga", "name": "Gamblers Anonymous",
     "what": "These are meetings for people who think they might have a gambling problem.",
     "how": "In person, online or by phone", "topics": BETTING_TOPICS,
     "links": [("Find a meeting", "https://gamblersanonymous.org/find-a-meeting/")]},
    {"id": "itaa", "name": "Internet and Technology Addicts Anonymous (ITAA)",
     "what": "These are free meetings for people who use technology compulsively, like AI, games, social media or "
             "dating apps.",
     "how": "Online, by phone and in person", "topics": ["ai", "gaming", "loot_boxes", "social_media", "dating_apps"],
     "links": [("Join a meeting", "https://internetaddictsanonymous.org/online-meeting-schedule/")]},
    {"id": "da", "name": "Debtors Anonymous",
     "what": "This is for people whose use of unsecured debt, such as credit cards, causes problems in their lives.",
     "how": "By phone, online and in person", "topics": ["shopping"],
     "links": [("Virtual meetings", "https://debtorsanonymous.org/meeting-search-virtual-first/"),
               ("In-person meetings", "https://debtorsanonymous.org/meeting-search-f2f/")]},
    {"id": "alanon", "name": "Al-Anon Family Groups",
     "what": "This is for people who are worried about someone else's drinking, and Alateen is the program for "
             "teens.",
     "how": "In person and online", "topics": ["someone_close"],
     "links": [("Find a meeting", "https://al-anon.org/al-anon-meetings/find-an-al-anon-meeting/")]},
    {"id": "gamanon", "name": "Gam-Anon",
     "what": "This is for family and friends of someone who gambles.",
     "how": "In person and online", "topics": ["someone_gambles"],
     "links": [("Meeting directory", "https://www.gam-anon.org/meeting-directory")]},
    {"id": "nami_connection", "name": "NAMI Connection Recovery Support Group",
     "what": "This is a free group led by peers for adults who had symptoms of a mental health condition, and many "
             "of the groups meet online.",
     "how": "Through your local NAMI affiliate, online and in person", "topics": ["depression", "anxiety", "loneliness"],
     "links": [("Find a group", "https://www.nami.org/support-groups/nami-connection/")]},
    {"id": "dbsa", "name": "DBSA support groups",
     "what": "These are peer support groups from the Depression and Bipolar Support Alliance, for people who live "
             "with depression or bipolar disorder.",
     "how": "Online and in person", "topics": ["depression"],
     "links": [("Online groups", "https://www.dbsalliance.org/support/chapters-and-support-groups/online-support-groups/"),
               ("In-person groups", "https://www.dbsalliance.org/support/chapters-and-support-groups/find-a-support-group/")]},
    {"id": "adaa", "name": "ADAA Anxiety and Depression Support Community",
     "what": "This is a free and anonymous online community from the Anxiety and Depression Association of America, "
             "on HealthUnlocked.",
     "how": "Online", "topics": ["anxiety", "depression"],
     "links": [("Join the community", "https://healthunlocked.com/anxiety-depression-support")]},
    {"id": "amf", "name": "HealGrief: Actively Moving Forward",
     "what": "This community started for grieving young adults, and it runs through the AMF app.",
     "how": "Online, in the app", "topics": ["grief"],
     "links": [("About the program", "https://healgrief.org/actively-moving-forward/")]},
    {"id": "alliance_ed", "name": "National Alliance for Eating Disorders",
     "what": "Free weekly support groups led by therapists, and a helpline at (866) 662-1235, Monday to Friday "
             "from 9 am to 7 pm Eastern. Neither of them is a crisis service.",
     "how": "Online", "topics": ["eating"],
     "links": [("Support groups", "https://www.allianceforeatingdisorders.com/groups/")]},
    {"id": "gettested", "name": "CDC GetTested",
     "what": "It finds free and confidential testing near you by ZIP code, for HIV and other STIs and for hepatitis.",
     "how": "Online", "topics": ["sti", "hiv_testing"],
     "links": [("Find testing", "https://gettested.cdc.gov/")]},
    {"id": "hiv_locator", "name": "HIV.gov Locator",
     "what": "It finds places near you for HIV testing, PrEP and PEP, and for HIV care.",
     "how": "Online", "topics": ["hiv_testing", "hiv_exposure", "sti"],
     "links": [("Open the locator", "https://locator.hiv.gov/")]},
    {"id": "asha", "name": "American Sexual Health Association",
     "what": "A nonprofit that gives plain answers about STIs and has a Herpes Resource Center, and it does not "
             "judge you.",
     "how": "Online", "topics": ["sti"],
     "links": [("Website", "https://www.ashasexualhealth.org/")]},

    # ---- lines you can call or text ----------------------------------------------------------------------
    {"id": "nami_tya", "line": True, "name": "NAMI Teen & Young Adult HelpLine",
     "what": "Talk with a trained young adult who has been through hard things too. Text Friend to 62640 or call "
             "1-800-950-6264, Monday to Friday from 10 am to 10 pm Eastern. It is not a crisis line.",
     "how": "Text, phone or chat", "topics": ["loneliness", "depression", "anxiety"],
     "links": [("Website", "https://www.nami.org/talktous")]},
    {"id": "myreset", "line": True, "name": "National Problem Gambling Helpline",
     "what": "Call or text 1-800-MY-RESET (1-800-697-3738), or chat online, at any hour. It is for family and "
             "friends as well.",
     "how": "Phone, text or chat, 24 hours", "topics": BETTING_TOPICS + ["loot_boxes", "someone_gambles"],
     "links": [("Website", "https://www.ncpgambling.org/help-treatment/")]},
    {"id": "samhsa", "line": True, "name": "SAMHSA National Helpline",
     "what": "Free and confidential treatment referral and information at 1-800-662-4357, 24 hours a day, "
             "every day. FindTreatment.gov lists treatment near you.",
     "how": "Phone, 24 hours", "topics": SUBSTANCE_TOPICS + ["someone_close"],
     "links": [("FindTreatment.gov", "https://findtreatment.gov/")]},
    {"id": "ex_program", "line": True, "name": "EX Program by Truth Initiative",
     "what": "A free text program that helps young people quit vaping and other nicotine. It used to be called "
             "This is Quitting. Text EXPROGRAM to 88709.",
     "how": "Text messages", "topics": ["nicotine"],
     "links": [("About", "https://truthinitiative.org/thisisquitting")]},
    {"id": "quitnow", "line": True, "name": "1-800-QUIT-NOW",
     "what": "Free coaching from the quitline of your state, for cigarettes, vapes and other tobacco. Call "
             "1-800-784-8669.",
     "how": "Phone", "topics": ["nicotine"], "links": []},
    {"id": "rainn", "line": True, "name": "RAINN National Sexual Assault Hotline",
     "what": "It is free and confidential and open at any hour. You can call 800-656-HOPE (4673), text HOPE to 64673 "
             "or chat online.",
     "how": "Phone, chat or text, 24 hours", "topics": ["sexual_assault"],
     "links": [("Website", "https://rainn.org/")]},
    {"id": "loveisrespect", "line": True, "name": "love is respect",
     "what": "This is for dating relationships. You can call 1-866-331-9474, text LOVEIS to 22522 or chat online "
             "with an advocate.",
     "how": "Phone, text or chat", "topics": ["relationship_violence"],
     "links": [("Website", "https://www.loveisrespect.org/")]},
    {"id": "ndvh", "line": True, "name": "National Domestic Violence Hotline",
     "what": "This is for any relationship. You can call 1-800-799-SAFE (7233) or text START to 88788 at any hour.",
     "how": "Phone, text or chat, 24 hours", "topics": ["relationship_violence"],
     "links": [("Website", "https://www.thehotline.org/")]},
    {"id": "trafficking", "line": True, "name": "National Human Trafficking Hotline",
     "what": "Call 1-888-373-7888 or text 233733 at any hour if someone is forcing or tricking you to work or to "
             "sell drugs or sex. It is not part of law enforcement, although in some cases it may pass a tip to the "
             "authorities.",
     "how": "Phone, text or chat, 24 hours", "topics": ["pressure_to_harm"],
     "links": [("Website", "https://humantraffickinghotline.org/")]},
    {"id": "exitusa", "line": True, "name": "ExitUSA by Life After Hate",
     "what": "Free and confidential help for people who want to leave a violent extremist or hate group. Call or "
             "text 612-888-EXIT (3948).",
     "how": "Phone or text", "topics": ["pressure_to_harm"],
     "links": [("Website", "https://www.lifeafterhate.org/exitusa/")]},
    {"id": "lifeline", "line": True, "name": "988 Suicide & Crisis Lifeline",
     "what": "Call or text 988, or chat online, at any hour. The Lifeline is for people who have thoughts of "
             "hurting someone else too.",
     "how": "Phone, text or chat, 24 hours", "topics": RISK_TO_OTHERS,
     "links": [("Website", "https://988lifeline.org/")]},
]
GROUPS_BY_ID = {g["id"]: g for g in GROUPS}

# ---- what to do now ---------------------------------------------------------------------------------------
# One short note per topic, each checked against the page it cites, in the spirit of the reviewed entries of
# dotMate. They are general information and not medical advice.
CHECKED = "December 2026"
_988 = ("988 Suicide & Crisis Lifeline", "https://988lifeline.org/")
_NCPG = ("National Council on Problem Gambling", "https://www.ncpgambling.org/help-treatment/")
_SAMHSA = ("SAMHSA, FindTreatment.gov", "https://findtreatment.gov/")
NOTES = {
    "crisis": ("Call or text 988 now, at any hour, or chat at 988lifeline.org. If you are in danger right now, call "
               "911. You can also text HOME to 741741.", [_988]),
    "harm_others": ("If you think you might hurt someone soon, call 911. You can also call or text 988, because the "
                    "Lifeline is for thoughts of hurting someone else too, and a counselor can help with the anger "
                    "or the thoughts behind it.", [_988]),
    "pressure_to_harm": ("Being pushed or groomed into crime or violence is not your fault, and you can get out of "
                         "it. If you are in danger now, call 911. If someone is forcing or tricking you to work or "
                         "to sell drugs or sex, the National Human Trafficking Hotline answers at any hour at "
                         "1-888-373-7888, or by text at 233733. To leave a violent extremist or hate group, ExitUSA "
                         "takes calls and texts at 612-888-3948.",
                         [("National Human Trafficking Hotline", "https://humantraffickinghotline.org/"),
                          ("Life After Hate, ExitUSA", "https://www.lifeafterhate.org/exitusa/")]),
    "hiv_exposure": ("If you might have been exposed to HIV in the last 72 hours, go to an emergency room, an urgent "
                     "care or a clinic today and ask about PEP. PEP works best when it starts within 24 hours, and it "
                     "does not work if it starts after 72 hours.",
                     [("HIV.gov, Post-Exposure Prophylaxis",
                       "https://www.hiv.gov/hiv-basics/hiv-prevention/using-hiv-medication-to-reduce-risk/post-exposure-prophylaxis")]),
    "hiv_testing": ("An HIV test is quick and it is often free, and you can also test yourself at home. PrEP is a "
                    "medicine that lowers the chance of getting HIV from sex by about 99 percent when you take it as "
                    "prescribed. The HIV.gov Locator can find a place near you for a test or for PrEP.",
                    [("HIV.gov Locator", "https://locator.hiv.gov/")]),
    "sti": ("STIs are common, and most of them are easy to test for and treat. Herpes has no cure, but medicine "
            "can shorten outbreaks and lower the chance of passing it on. A diagnosis can bring a lot of worry or "
            "shame, and a counselor can help with that and with telling a partner. CDC GetTested finds free and "
            "low cost testing near you.",
            [("CDC GetTested", "https://gettested.cdc.gov/"),
             ("American Sexual Health Association", "https://www.ashasexualhealth.org/")]),
    "sexual_assault": ("If you are not safe right now, call 911. What happened is not your fault. The RAINN hotline "
                       "is confidential and open at any hour, and you can call it at 800-656-4673 or text HOPE to "
                       "64673. A medical forensic exam does not need a police report, and an advocate can explain "
                       "your options so that you decide what happens next.",
                       [("RAINN", "https://rainn.org/")]),
    "relationship_violence": ("If you are in danger now, call 911. For a dating relationship you can call love is "
                              "respect at 1-866-331-9474 or text LOVEIS to 22522, and for any relationship you can "
                              "call the National Domestic Violence Hotline at 1-800-799-7233 or text START to 88788. "
                              "The advocates at both of them help people plan how to stay safe.",
                              [("love is respect", "https://www.loveisrespect.org/"),
                               ("National Domestic Violence Hotline", "https://www.thehotline.org/")]),
    "depression": ("If you have felt low or hopeless for two weeks or more, please talk with a counselor or a "
                   "doctor. Depression is common and it can be treated, and if you have thoughts of suicide, call or "
                   "text 988.",
                   [("National Institute of Mental Health, Depression", "https://www.nimh.nih.gov/health/topics/depression")]),
    "anxiety": ("With an anxiety disorder the worry does not go away and it can get worse over time, but it can be "
                "treated. If panic or worry gets in the way of your classes or your sleep, the drop-in hours or a "
                "short skills group are a good start.",
                [("National Institute of Mental Health, Anxiety Disorders",
                  "https://www.nimh.nih.gov/health/topics/anxiety-disorders")]),
    "loneliness": ("Loneliness is very common and it is a health problem, it does not mean that something is wrong "
                   "with you. Small steps help, like joining a group that meets every week or reaching out to one "
                   "person, and on a hard evening you can chat with a therapist.",
                   [("U.S. Surgeon General, Our Epidemic of Loneliness and Isolation (2023)",
                     "https://www.hhs.gov/surgeongeneral/reports-and-publications/connection/index.html")]),
    "grief": ("Grief can show up as sadness or anger, and also as trouble with sleeping or concentrating, and there "
              "is no right way or timeline for it. You can ask your professors for more time, and the 988 Lifeline "
              "is there for anyone in emotional distress, also for grief.", [_988]),
    "substances": ("If you want to cut down or stop, you do not have to do it alone. The SAMHSA National Helpline at "
                   "1-800-662-4357 is free and confidential and it is open at any hour, and FindTreatment.gov lists "
                   "treatment near you.", [_SAMHSA]),
    "alcohol": ("Rethinking Drinking, from the National Institute on Alcohol Abuse and Alcoholism, has a quick check "
                "of your drinking pattern and tips for cutting down. If someone has passed out and cannot be woken, "
                "or is breathing slowly, call 911 and stay with them.",
                [("NIAAA, Rethinking Drinking", "https://rethinkingdrinking.niaaa.nih.gov/")]),
    "cannabis": ("If cannabis gets in the way of your classes or your sleep, or you tried to cut down and could not, "
                 "it is worth talking about it. The SAMHSA National Helpline at 1-800-662-4357 is free and "
                 "confidential, and Marijuana Anonymous meets online.", [_SAMHSA]),
    "nicotine": ("You do not have to quit nicotine alone. Text EXPROGRAM to 88709 for the EX Program, which helps "
                 "young people quit vaping, or call 1-800-QUIT-NOW (1-800-784-8669) for free coaching from your "
                 "state's quitline.", [("Truth Initiative, EX Program", "https://truthinitiative.org/thisisquitting")]),
    "drugs": ("Carry naloxone if you or a friend uses opioids. If someone does not wake up, breathes very slowly or "
              "not at all, or has very small pupils, call 911 and give naloxone if you have it, and stay with them.",
              [("CDC, Stop Overdose", "https://www.cdc.gov/stop-overdose/response/")]),
    "gambling": ("If betting costs more money or time than you planned, or you keep chasing losses, the National "
                 "Problem Gambling Helpline is free and confidential at any hour: call or text 1-800-MY-RESET "
                 "(1-800-697-3738).", [_NCPG]),
    "someone_gambles": ("Living with someone else's gambling is hard on you too. The National Problem Gambling "
                        "Helpline (call or text 1-800-MY-RESET) is for family and friends as well, and Gam-Anon meets "
                        "for them.", [_NCPG]),
    "prediction_markets": ("Contracts on games and events can pull you in the way betting does. If it is hard to "
                           "stop, the National Problem Gambling Helpline (call or text 1-800-MY-RESET) is free and "
                           "confidential at any hour.", [_NCPG]),
    "fantasy_sports": ("Fantasy and pick'em apps with money prizes can work a lot like betting. If it is hard to "
                       "stop, the National Problem Gambling Helpline (call or text 1-800-MY-RESET) is free and "
                       "confidential at any hour.", [_NCPG]),
    "sweepstakes": ("Sweepstakes and social casinos sell coins that can sometimes be cashed out, and they can pull "
                    "you in like a casino. If it is hard to stop, the National Problem Gambling Helpline (call or "
                    "text 1-800-MY-RESET) is free and confidential at any hour.", [_NCPG]),
    "trading": ("The investor education office of the SEC warns that day trading is risky, and even more with "
                "borrowed money or options. If you trade to escape stress or you cannot stop checking the prices, a "
                "counselor can help, also when the account is up.",
                [("Investor.gov, Thinking of Day Trading? Know the Risks",
                  "https://www.investor.gov/additional-resources/spotlight/directors-take/thinking-day-trading-know-risks")]),
    "shopping": ("If spending or debt feels out of control, a nonprofit credit counselor can help with a budget and "
                 "a plan for the debt. The Consumer Financial Protection Bureau suggests the National Foundation for "
                 "Credit Counseling (800-388-2227) or the Financial Counseling Association of America (800-450-1794).",
                 [("Consumer Financial Protection Bureau, What is credit counseling?",
                   "https://www.consumerfinance.gov/ask-cfpb/what-is-credit-counseling-en-1451/")]),
    "gaming": ("The World Health Organization describes gaming disorder as losing control over gaming and putting it "
               "ahead of other things, and going on with it even when it causes harm, usually for a year or more. If "
               "that sounds like you, the Screen Balance group or the drop-in hours are a good place to start.",
               [("World Health Organization, Gaming disorder", "https://www.who.int/news-room/q-a-detail/gaming-disorder")]),
    "loot_boxes": ("Loot boxes and gacha pulls mix paying with chance, the way gambling does. Removing saved cards "
                   "and setting a spending limit in the store settings makes it easier to stop, and the National "
                   "Problem Gambling Helpline (call or text 1-800-MY-RESET) is free at any hour.", [_NCPG]),
    "social_media": ("If scrolling cuts into your sleep or you feel worse after it, try to keep the phone out of the "
                     "bedroom at night and turn off the notifications. The Surgeon General's advisory on social "
                     "media has a tip sheet that was made with young people.",
                     [("U.S. Surgeon General, Social Media and Youth Mental Health (2023)",
                       "https://www.hhs.gov/surgeongeneral/reports-and-publications/youth-mental-health/social-media/index.html")]),
    "dating_apps": ("If swiping takes hours or leaves you feeling worse about yourself, set times for the apps and "
                    "turn off their notifications. ITAA meetings include people who use dating apps compulsively.",
                    [("Internet and Technology Addicts Anonymous", "https://internetaddictsanonymous.org/online-meeting-schedule/")]),
    "ai": ("AI chatbots do not replace people or professional care, and the American Psychological Association "
           "advises against relying on them in a crisis. If you talk to a chatbot instead of friends, or late into "
           "the night, a counselor or the Screen Balance group can help you find a balance.",
           [("American Psychological Association, Health advisory on AI chatbots and wellness apps (2025)",
             "https://www.apa.org/topics/artificial-intelligence-machine-learning/health-advisory-chatbots-wellness-apps")]),
    "eating": ("Eating disorders can affect anyone. The National Alliance for Eating Disorders has a free helpline at "
               "(866) 662-1235, Monday to Friday from 9 am to 7 pm Eastern, and free support groups. Neither of them "
               "is a crisis service.",
               [("National Alliance for Eating Disorders", "https://www.allianceforeatingdisorders.com/groups/")]),
    "someone_close": ("When someone close to you drinks or uses drugs, you can get support for yourself, whether or "
                      "not they change. Al-Anon (and Alateen for teens) meets in person and online, and the SAMHSA "
                      "National Helpline (1-800-662-4357) can point you to help for them.",
                      [("Al-Anon Family Groups", "https://al-anon.org/al-anon-meetings/find-an-al-anon-meeting/"),
                       _SAMHSA]),
}


SAFETY_FIRST = ["crisis", "pressure_to_harm", "harm_others", "hiv_exposure", "sexual_assault", "relationship_violence"]


def notes_for(topics, limit=None):
    """The notes for the topics, the safety ones first and then the others in their order, as (topic, text, sources)."""
    first = [t for t in SAFETY_FIRST if t in topics]
    rest = [t for t in topics if t not in first]
    out = [(t, NOTES[t][0], NOTES[t][1]) for t in first + rest if t in NOTES]
    return out[:limit] if limit else out


def detect(text):
    """Topics found in a piece of text, in the order they appear, with crisis always first.

    "substances" is the general topic behind words like "addicted", so it is dropped when a more specific topic
    was found too ("addicted to my phone" is about the phone).
    """
    found = [name for name, _, _ in matcher.spot(text, _COMPILED)]
    if "substances" in found and any(t in found for t in SUBSTANCE_TOPICS[1:] + BEHAVIOR_TOPICS + ["eating"]):
        found.remove("substances")
    if "crisis" in found:
        found.remove("crisis")
        found.insert(0, "crisis")
    return found


def topics_for_checkin(view):
    """Topics that follow from the answers of a check-in, the strongest first, because the short list of groups
    on the results page is filled in this order.

    First what the student said in their own words or ticked (the things they feel addicted to, the AI statement,
    the topics found in what they wrote), then substances used weekly or more often, then the two questionnaires,
    then the life events, and last the substances used less than weekly. One heavy drinking day in a year should not
    push a group for the thing a student named out of the short list. A topic the student marked as "not what I
    meant" is left out. view["codes"] holds the coded free text; a check-in from before the codes existed has none,
    and then its "something else" text is read again.
    """
    habits = scoring.clean_habits(view["habits"])
    out = []

    def add(t):
        if t and t not in out:
            out.append(t)

    codes = view.get("codes")
    if codes is None:
        codes = [{"topic": t, "field": "other", "confirmed": None} for t in detect(habits["other"])]
    written = [c["topic"] for c in codes if c.get("confirmed") is not False]
    if view["self_harm_risk"] or "crisis" in written:
        add("crisis")
    for t in written:
        if t in RISK_TO_OTHERS or t in SEXUAL_WELLNESS_TOPICS:
            add(t)
    for key in habits["addictions"]:
        add(ADDICTION_TOPIC.get(key))
    if habits["ai"] is not None and habits["ai"] >= 3:
        add("ai")
    for t in written:
        add(t)
    for key in scoring.TAPS1_KEYS:
        if habits["taps"].get(key, 0) >= 3:
            add(TAPS_TOPIC[key])
    if view["phq9_total"] >= 10:
        add("depression")
    if view["gad7_total"] >= 10:
        add("anxiety")
    for key in view["context"]:
        add(CONTEXT_TOPIC.get(key))
    for key in scoring.TAPS1_KEYS:
        if habits["taps"].get(key, 0) >= 1:
            add(TAPS_TOPIC[key])
    return out


SHORT_LIST = {"campus": 2, "national": 3, "line": 2}


def _kind(g):
    return "campus" if g.get("campus") else "line" if g.get("line") else "national"


def groups_for(topics, short=False):
    """Groups for the topics: campus groups first, then national groups, then lines to call or text.

    Within each kind the topics take turns, and each topic picks its most specific group first (the one with the
    fewest topics), so a student who mentioned three things sees something for each of them. The short list keeps
    a few of each kind.
    """
    topics = [t for t in topics if t != "crisis"]
    out = []
    for kind in ("campus", "national", "line"):
        queues = [sorted((g for g in GROUPS if _kind(g) == kind and t in g["topics"]), key=lambda g: len(g["topics"]))
                  for t in topics]
        picked = []
        while any(queues):
            for q in queues:
                while q and q[0] in picked:
                    q.pop(0)
                if q:
                    picked.append(q.pop(0))
        out += picked[:SHORT_LIST[kind]] if short else picked
    return out
