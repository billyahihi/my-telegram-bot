import logging
import random
import asyncio
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from datetime import time
from uuid import uuid4
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
    CallbackQueryHandler,
    PollAnswerHandler,
    PicklePersistence,
)
from thefuzz import fuzz
from gtts import gTTS
from pydub import AudioSegment
import os
import tempfile

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# --- Your Food & Beverage Data (Updated from all provided documents) ---
FNB_DATA = {
    # Food Data from Guidebooks
    "bread platter": """Our complimentary Bread Platter consists of:
- Sourdough Baguette: Made with flour, olive oil, salt, water, and yeast.
- Garlic Butter: A blend of butter, parsley, garlic, Tabasco, Worcestershire sauce, and salt.
- Chimichurri: A mix of flat parsley, oregano, chili flakes, olive oil, capsicum, onion, garlic, coriander, pomace oil, white vinegar, salt, and pepper.
- Garlic Confit: Garlic slow-cooked in olive oil with salt.""",
    "oscietra caviar": """One of the most prized types of caviar, obtained from the Ossetra sturgeon. It varies in color from deep brown to gold. Lighter varieties are more sought after as they have the richest flavor and come from the oldest sturgeon.""",
    "golden queen caviar": """Also known as Imperial Mandarin Caviar, it comes from the hybrid sturgeon Schrenckii x Dauricus. It's distinguished by its range of colors from gold to brown and is known for its exceptionally firm and robust grains.""",
    "argentinian beef soup": """A hearty soup made with Beef Chuck Roll, potato, onion, tomato paste, brown sauce, flour, bay leaves, sweet paprika, vegetable oil, and Maldon salt. Each serving contains 50g of diced chuck roll.""",
    "lobster and crab meat soup": """A rich and creamy soup with back crab, shrimp, celery, carrot, onion, butter, fresh tomato, brown sauce, flour, bay leaves, tomato paste, and water. Garnished with a piece of chopped shrimp.""",
    "salchicha": """A type of sausage made from ground beef, beef fat, black pepper, sweet paprika, fresh chili, cayenne pepper, ground bay leaves, roasted garlic, and sparkling water. It is served with a mixed green salad on a wooden bread board. The raw weight is 150g and it contains pork.""",
    "chorizo beef": """A flavorful beef sausage made from ground beef, beef fat, black pepper, sweet paprika, ground bay leaves, oregano, roasted garlic, and sparkling water. Served with a mixed green salad on a wooden bread board. The raw weight is 150g.""",
    "beef empanada": """A classic Argentinian pastry. The dough is made of wheat flour, butter, egg, salt, sugar, and white vinegar. The filling contains minced beef, red and green capsicum, garlic, celery, onion, green olives, coriander, brown sauce, and spices. Served with 15g of Chimichurri sauce.""",
    "beef carpaccio": """Thinly sliced beef filet (80g), served with Maldon salt, olive oil, arugula leaves, sliced Grana Padano cheese (10g), and a lemon wedge on the side.""",
    "el gaucho tartare": """A classic tartare made with 80-100g of raw, finely chopped beef filet, red onion, capers, olive oil, Worcestershire sauce, Tabasco, salt, and pepper. It's topped with a quail egg and served with 6 pieces of toasted bread and fries.""",
    "provoleta": """A dish of melted Provolone cheese (125g) with oregano, paprika powder, pepper, Maldon salt, and a slice of tomato. A pinch of salt is added on top of the tomatoes when served.""",
    "provoleta with beef chorizo": """Our classic Provoleta served with 150g (raw weight) of Beef Chorizo.""",
    "jamon iberico": """The finest ham in the world. We serve 70g of Jamón Ibérico (Joselito) with 2 pieces of toast, olive oil, and Maldon salt. It's a 100% natural ham, fragrant and delicate, with a shiny pink to purplish-red appearance.""",
    "foie gras": """A delicacy from France. We serve 90-100g of duck liver (Foie Gras) with mashed potatoes, caramelized apples, and apple sauce.""",
    "cheese platter": """A selection of four cheeses: Camembert (France), Comté (6 months, France), Grana Padano (Italy), and Truffle Gouda (Holland). Served with Envy apple slices, walnuts, and our house bread.""",
    "arugula salad": """A fresh salad of arugula (rocket), cherry tomatoes, Grana Padano cheese, and red onion, served with our house balsamic dressing.""",
    "caesar salad": """Made with hearts of romaine lettuce, our house Caesar dressing, bacon, croutons, and Grana Padano cheese. The dressing contains anchovies.""",
    "greek salad": """A mix of cucumber, large peeled tomatoes, cherry tomatoes, green capsicum, red onion, Kalamata olives, oregano, and 60g of feta cheese. Dressed with salt, lemon juice, and extra virgin olive oil.""",
    "burrata & cherry tomato": """Fresh Burrata cheese served with cherry tomatoes, basil leaf, a pinch of Maldon salt, and our balsamic dressing.""",
    "salmon": """A 220-230g filet of Atlantic Salmon from Norway, seasoned with salt and olive oil. Served with sautéed spring vegetables and 120g of mashed potatoes.""",
    "black cod": """Also known as Snow Fish, our Black Cod from France is known for its oil-rich texture and thick flakes. A 220-230g portion is oven-baked with olive oil, garlic butter, lemon, and salt. Served with sautéed spring vegetables and 120g of mashed potatoes.""",
    "pork ribs": """A 450g (raw weight) rack of Kurobuta/Ibérico pork ribs, slow-cooked and glazed with our sweet and tasty BBQ sauce. Served with fries.""",
    "lamb chops": """300g (raw weight) of Australian lamb chops, cooked on the grill. We recommend serving them medium or above, as they can be chewy if cooked less.""",
    "beef burger": """A 220g handcrafted patty made from four cuts of beef (striploin, ribeye, filet, chuck roll) mixed with sautéed onions and salt. Served with fries. Can be customized with cheddar cheese or bacon.""",
    "wagyu burger": """A premium 220g patty made from a blend of Wagyu brisket, ribeye, striploin, and filet, mixed with sautéed onions and salt. Served with fries.""",
    "spaghetti bolognese": """Your choice of pasta with our rich Bolognese sauce, made from minced beef, onion, carrot, celery, and a tomato-based sauce. Topped with Parmesan cheese.""",
    "truffle pasta": """Your choice of pasta in a creamy sauce made with fresh whipped cream, black truffle with mushroom, white truffle with porcini, and sliced champignon mushrooms.""",
    "mashed potato": """Creamy mashed potatoes made with butter and cream. Also available as Garlic Mashed Potato or Truffle Mashed Potato.""",
    "mac and cheese": """Classic macaroni in a rich cream sauce with Parmesan cheese, topped with a savory 'mimosa' crumb. Also available as Truffle Mac and Cheese.""",
    "creamed spinach": """Fresh spinach in a cream sauce with Parmesan cheese. Also available sautéed with garlic or simply steamed.""",
    "chocolate cake": """Our homemade chocolate cake, served with chocolate sauce and a scoop of vanilla ice cream.""",
    "cheesecake": """A homemade cold cheesecake with a cream cheese base and a mixed berry sauce.""",
    "flan caramel": """A traditional caramel flan made with milk, egg yolk, sugar, and vanilla, served with a caramel sauce.""",

    # Sauces
    "chimichurri sauce": "Ingredients: Flat parsley, oregano, chili flakes, extra virgin olive oil, red capsicum, green capsicum, onion, chopped garlic, coriander, pomace oil, white vinegar, salt and pepper.",
    "wild mushroom sauce": "Ingredients: Sliced mushrooms, dried mushrooms, brown sauce, butter, mushroom stock, Maldon salt, pepper and whipping cream.",
    "blue cheese sauce": "Ingredients: Blue cheese, whipping cream, garlic cloves, brown sauce and butter.",
    "béarnaise sauce": "Ingredients: Melted butter, egg yolk, tarragon leaves, tarragon vinegar, Maldon salt, Worcestershire sauce, Tabasco.",
    "truffle sauce": "Ingredients: Cognac, black truffle with mushroom, white truffle with porcini, red onion, olive oil, whipping cream, brown sauce, water and salt.",
    "bbq sauce": "Ingredients: White vinegar, balsamic vinegar, soya sauce, Worcestershire sauce, tabasco, smoked liquid, ketchup, ice. For SPICY version: add chili sauce, chili flakes and tabasco.",
    "pepper sauce": "Ingredients: Brown sauce, red wine sauce, black pepper, pepper corn, whipping cream, brandy, butter and salt.",
    "red wine sauce": "Ingredients: Brown sauce, butter and red wine.",
    
    # Side Dishes
    "french fries": "Classic French Fries, 200g raw portion.",
    "sweet potato fries": "Sweet Potato Fries, 180g raw portion.",
    "truffle fries": "Fries tossed with black truffle paste, white truffle oil, parmesan powder, and grated Grana Padano.",
    "potato gratin": "Thin slices of layered potato with a rich cream sauce.",
    "sautéed mushrooms": "Swiss brown champignons, sautéed with white and yellow onions, butter, and white wine.",
    "baby broccoli": "Can be ordered sautéed with garlic and butter, or steamed with salt and garlic.",
    "corn on cob": "Four 4cm pieces of boiled corn, soaked with butter and topped with Maldon salt.",
    "baked potato": "Oven baked potato with salt and olive oil, served with sour cream.",
    "spring vegetables": "A mix of baby carrot, mushrooms, broccoli, asparagus, and baby zucchini. Can be ordered sautéed or steamed.",

    # Beef Cuts
    "rib eye": "Composed of the Longisimus Dorsi (the 'eye'), Spinalis (the 'cap'), and Complexus muscles. It is both flavoursome and tender, coming from the lightly worked upper rib cage area. Its marbling makes it very good for fast and hot cooking.",
    "new york striploin": "Cut from the beef short loin, just behind the rib area. It has an intense flavor with bold, beefy notes. People love it for its great bite and solid chew. The rich marbling creates a robust flavor.",
    "filet": "Also known as Tenderloin. A very tender steak muscle from the lower middle of the back. The muscle does the least work, making it very tender. It is also a very lean cut with little fat running through it.",
    "t-bone": "A cut with both filet and striploin on a T-shaped bone. It combines the tenderness of the filet side and the rich flavor of the striploin side. Recommended doneness is Medium-Rare (MR).",
    "porterhouse": "Similar to a T-Bone but with a larger filet portion, offering a perfect balance of tenderness and flavor. Recommended doneness is Medium-Rare (MR).",
    "tomahawk": "The same steak and muscle group as a rib eye, but with a long bone attached that extends past the steak, making for a great presentation.",

    # Wine Data from PDF
    "laurent-perrier la cuvée brut 1/2 nv 37.5cl": {
        "description": """Grape Varietals: Chardonnay, Pinot Noir\nProfile: Half-bottle format of La Cuvée, dry, medium body.\nKey Points:\n- Fresh and lively small format\n- Crisp apple, toast and minerality""",
        "ipa": "/lo.ʁɑ̃.pɛ.ʁje la ky.ve bʁyt/",
        "pronunciation_lang": "fr"
    },
    "borgo sanlea prosecco brut doc nv 75cl": {
        "description": """Grape Varietals: Glera\nProfile: Refreshing sparkling wine with fine bubbles, dry, medium body.\nKey Points:\n- Charmat method with cool fermentation.\n- Pear, citrus and floral aromas""",
        "ipa": "/ˈbɔr.ɡo sanˈle.o proˈsek.ko brut dok/",
        "pronunciation_lang": "it"
    },
    "giesen marlborough pinot noir 2020 75cl": {
        "description": """Grape Varietals: Pinot Noir\nProfile: Bright, juicy Marlborough Pinot Noir, dry, medium body.\nKey Points:\n- Steel fermentation for freshness\n- Cranberry, rose petal and spice""",
        "ipa": "/ˈɡiː.sən ˈmɑːl.bər.o ˈpiː.noʊ ˈnwɑːr/",
        "pronunciation_lang": "en"
    },
    "fantinel borgo tesis pinot grigio friuli 2023 75cl": {
        "description": """Grape Varietals: Pinot Grigio\nProfile: Fresh, crisp Pinot Grigio with alpine lift, dry, medium body.\nKey Points:\n- Fermented cool to preserve freshness\n- Pear, apple and saline lift""",
        "ipa": "/fan.tiˈnɛl ˈbɔr.ɡo ˈte.sis ˈpiː.noʊ ˈɡriː.dʒoʊ friˈuː.li/",
        "pronunciation_lang": "it"
    },
    "louis latour bourgogne chardonnay 2022 75cl": {
        "description": """Grape Varietals: Chardonnay\nProfile: Classic Bourgogne Chardonnay with finesse, dry, medium body.\nKey Points:\n- Steel fermented with partial lees contact\n- Pear, almond and mineral lift""",
        "ipa": "/lwi laˈtuʁ buʁˈɡɔɲ ʃɑːrˈdoʊ.neɪ/",
        "pronunciation_lang": "fr"
    },
    "mirabeau en provence pure rose 2024 75cl": {
        "description": """Grape Varietals: Grenache, Cinsault, Syrah\nProfile: Bright and pure rose with citrus zest, dry, medium body.\nKey Points:\n- Steel fermented with zippy freshness\n- Grapefruit, white peach and flowers""",
        "ipa": "/mi.ʁaˈbo ɑ̃ pʁoˈvɑ̃s pjʊər roʊz/",
        "pronunciation_lang": "fr"
    },
    "la posta pizzella malbec 2023 75cl": {
        "description": """Grape Varietals: Malbec\nProfile: Mendoza Malbec from old vines, dry, medium to full body.\nKey Points:\n- Estate grown and oak aged\n- Blueberry, spice and minerality""",
        "ipa": "/lɑː ˈpoʊ.stə piˈze.lə ˈmæl.bɛk/",
        "pronunciation_lang": "es"
    },
    "woodstock mclaren vale cabernet 2018 75cl": {
        "description": """Grape Varietals: Cabernet Sauvignon\nProfile: Classic McLaren Vale Cabernet, dry, full body.\nKey Points:\n- Matured in barrel for 14 months\n- Blackcurrant, cedar and mint""",
        "ipa": "/ˈwʊd.stɑːk məˈklɛr.ən veɪl ˌkæb.ərˈneɪ/",
        "pronunciation_lang": "en"
    },
    "tenacity reserve old vine shiraz 2023 75cl": {
        "description": """Grape Varietals: Shiraz\nProfile: Old vine Shiraz with bold fruit, dry, full body.\nKey Points:\n- 18 months in French oak\n- Dark fruit, vanilla and bold tannins""",
        "ipa": "/təˈnæs.ə.ti rɪˈzɜːrv oʊld vaɪn ʃɪˈrɑːz/",
        "pronunciation_lang": "en"
    },
    "le volte dell'ornellaia 2021 75cl": {
        "description": """Grape Varietals: Merlot, Sangiovese, Cabernet Sauvignon\nProfile: Super Tuscan style red from Ornellaia estate, dry, full body.\nKey Points:\n- Fermented in oak, aged in barrique\n- Blackberry, plum and savory herb""",
        "ipa": "/le ˈvol.te del.lor.nelˈla.ja/",
        "pronunciation_lang": "it"
    },
    "chateau d esclans whispering angel rose 2023": {
        "description": """Grape Varietals: Grenache, Cinsault, Vermentino\nProfile: Famous Provence rosé, pale and elegant, dry, medium body.\nKey Points:\n- Stainless steel fermentation and short aging\n- Peach, rose petal and saline minerality""",
        "ipa": "/ʃɑː.toʊ desˈklɑ̃z ˈwɪs.pər.ɪŋ ˈeɪn.dʒəl roʊz/",
        "pronunciation_lang": "fr"
    },
    "opus one 2018 75cl": {
        "description": """Grape Varietals: Cabernet Sauvignon, Merlot, Cabernet Franc, Petit Verdot\nProfile: Legendary Napa blend with balance and power, dry, full body.\nKey Points:\n- Balanced between fruit and oak\n- Cassis, cocoa and dried herbs""",
        "ipa": "/ˈoʊpəs wʌn/",
        "pronunciation_lang": "en-US"
    },
    "tignanello igt 2019 75cl": {
        "description": """Grape Varietals: Cabernet Sauvignon, Sangiovese\nProfile: Structured and complex Tignanello, dry, full body.\nKey Points:\n- 18 months in French oak\n- Cassis, espresso and dried herbs""",
        "ipa": "/tiɲaˈnɛllo/",
        "pronunciation_lang": "it"
    },
    "laurent-perrier la cuvée brut nv 75cl": {
        "description": """Grape Varietals: Chardonnay, Pinot Noir\nProfile: Signature NV Brut with Chardonnay finesse, dry, medium body.\nKey Points:\n- Blend of 50% Chardonnay, aged on lees\n- White flowers, almond and citrus""",
        "ipa": "/lo.ʁɑ̃.pɛ.ʁje la ky.ve bʁyt/",
        "pronunciation_lang": "fr"
    },
    "laurent-perrier cuvee rose nv 75cl": {
        "description": """Grape Varietals: Pinot Noir\nProfile: Flagship rosé Champagne, dry, medium body.\nKey Points:\n- Bright, fruity and creamy profile\n- Cherry, spice and fresh mousse""",
        "ipa": "/lo.ʁɑ̃.pɛ.ʁje ky.ve ʁoz/",
        "pronunciation_lang": "fr"
    },
    "laurent-perrier grand siecle n26 nv 75cl": {
        "description": """Grape Varietals: Chardonnay, Pinot Noir\nProfile: Prestige cuvée with multi-vintage blend, dry, full body.\nKey Points:\n- Multi-vintage reserve wines\n- Hazelnut, honey and vibrant citrus""",
        "ipa": "/lo.ʁɑ̃.pɛ.ʁje ɡʁɑ̃ sjɛkl ɛn.vɛnt.sis/",
        "pronunciation_lang": "fr"
    },
    "paolo saracco moscato d'asti docg 2023 75cl": {
        "description": """Grape Varietals: Moscato Bianco\nProfile: Fresh and lightly sparkling Moscato with floral lift, sweet, medium body.\nKey Points:\n- Fermented in steel, low alcohol and sweet\n- Peach, orange blossom and honey""",
        "ipa": "/ˈpa.o.lo saˈrak.ko mosˈka.to daˈsti dokɡ/",
        "pronunciation_lang": "it"
    },
    "alta vista estate premium torrontes 2023 75cl": {
        "description": """Grape Varietals: Torrontés\nProfile: Aromatic white native to Argentina, off-dry, medium body.\nKey Points:\n- Steel fermented to preserve aromatics\n- Floral, citrus, and crisp acidity""",
        "ipa": "/ˈal.ta ˈvis.ta esˈteɪt ˈpɹi.mi.əm to.ɾonˈtes/",
        "pronunciation_lang": "es"
    },
    "bodega aleanna el enemigo chardonnay 2022 75cl": {
        "description": """Grape Varietals: Chardonnay\nProfile: Burgundian-style Chardonnay from Gualtallary, dry, full body.\nKey Points:\n- Aged 9 months in oak with batonnage\n- Citrus, pear and toasty almond""",
        "ipa": "/boˈde.ɡa a.leˈa.na el e.neˈmi.ɡo ʃaɾ.doˈne/",
        "pronunciation_lang": "es"
    },
    "dry creek vineyard fume blanc 2022 75cl": {
        "description": """Grape Varietals: Sauvignon Blanc\nProfile: Fumé-style Sauvignon Blanc with oak aging, dry, medium body.\nKey Points:\n- Partial oak aging for smoky complexity\n- Smoky citrus, melon and vanilla""",
        "ipa": "/dɹaɪ kɹik ˈvɪn.jɚd fyˈme blɑ̃/",
        "pronunciation_lang": "en"
    },
    "santiago ruiz albarino 2022 75cl": {
        "description": """Grape Varietals: Albariño\nProfile: Classic Albariño with saline finish, dry, medium body.\nKey Points:\n- Steel fermented, coastal influence\n- Lemon, stone and sea breeze""",
        "ipa": "/sanˈtja.ɡo ɾuiz al.baˈɾi.ɲo/",
        "pronunciation_lang": "es"
    },
    "dr.burklin-wolf estate riesling dry 2022 75cl": {
        "description": """Grape Varietals: Riesling\nProfile: Estate-grown dry Riesling with citrus and precision, dry, medium body.\nKey Points:\n- Fermented cool with precision\n- Lime, grapefruit and saline edge""",
        "ipa": "/dɔk.tɔɾ ˈbʏɾ.klɪn vɔlf ɛsˈteɪt ˈʁiːs.lɪŋ dɾaɪ/",
        "pronunciation_lang": "de"
    },
    "sirius bordeaux blanc 2023 75cl": {
        "description": """Grape Varietals: Sauvignon Blanc, Sémillon\nProfile: Classic Bordeaux white with crisp acidity, dry, medium body.\nKey Points:\n- Fermented in stainless steel tanks\n- Lemon, grapefruit and herbs""",
        "ipa": "/ˈsi.ɹi.əs bɔɾˈdoʊ blɑ̃/",
        "pronunciation_lang": "fr"
    },
    "domaine gerard fiou sancerre blanc 2023 75cl": {
        "description": """Grape Varietals: Sauvignon Blanc\nProfile: Mineral-driven classic Sauvignon Blanc, dry, light to medium body.\nKey Points:\n- Fermented in stainless steel with crisp finish\n- Lime, grass and wet stone""",
        "ipa": "/doˈmɛn ʒeˈʁaʁ fju sɑ̃ˈsɛʁ blɑ̃/",
        "pronunciation_lang": "fr"
    },
    "louis latour chablis chanfleure 2023 75cl": {
        "description": """Grape Varietals: Chardonnay\nProfile: Fresh and classic Chablis from Latour, dry, medium body.\nKey Points:\n- New vintage with similar style\n- Apple, flint and bright acidity""",
        "ipa": "/lwi laˈtuʁ ʃaˈbli ʃɑ̃ˈflœʁ/",
        "pronunciation_lang": "fr"
    },
    "elena walch pinot grigio 2022 75cl": {
        "description": """Grape Varietals: Pinot Grigio\nProfile: Classic Alto Adige Pinot Grigio, dry, medium body.\nKey Points:\n- Fermented and aged in stainless steel\n- Lemon, green apple and white flowers""",
        "ipa": "/eˈle.na valk ˈpi.not ˈgri.dʒo/",
        "pronunciation_lang": "it"
    },
    "ornellaia poggio alle gazze bl 2022 75cl": {
        "description": """Grape Varietals: Sauvignon Blanc, Vermentino\nProfile: Aromatic white from Ornellaia estate, dry, medium body.\nKey Points:\n- Steel and oak fermentation for texture\n- Lemon, almond and thyme""",
        "ipa": "/or.nelˈla.ja ˈpo.dʒo al.le ˈɡat.tse/",
        "pronunciation_lang": "it"
    },
    "tikal natural 2021 75cl": {
        "description": """Grape Varietals: Malbec, Syrah\nProfile: Natural fermentation with minimal sulfites, dry, medium to full body.\nKey Points:\n- Unfiltered, aged in concrete and oak\n- Plum, spice and freshness""",
        "ipa": "/tiˈkal na.tuˈɾal/",
        "pronunciation_lang": "es"
    },
    "ernesto catena vineyards alma negra 2019 75cl": {
        "description": """Grape Varietals: Malbec, Bonarda, Cabernet Franc\nProfile: Mysterious red blend from Ernesto Catena, dry, full body.\nKey Points:\n- Aged in concrete and barrel\n- Blackberry, violet and spice""",
        "ipa": "/eɾˈnes.to kaˈte.na ˈvin.jaɾdz ˈal.ma ˈne.ɡɾa/",
        "pronunciation_lang": "es"
    },
    "bodega aleanna el enemigo cabernet franc 2021 75cl": {
        "description": """Grape Varietals: Cabernet Franc\nProfile: Cabernet Franc-driven with herbaceous complexity, dry, medium to full body.\nKey Points:\n- Aged 15 months in French oak\n- Bell pepper, cherry and graphite notes.""",
        "ipa": "/boˈde.ɡa a.leˈa.na el e.neˈmi.ɡo ka.beɾˈne fɾɑ̃/",
        "pronunciation_lang": "es"
    },
    "bodega aleanna el enemigo malbec 2020 75cl": {
        "description": """Grape Varietals: Malbec\nProfile: Rich Malbec with black fruit and structure, dry, full body.\nKey Points:\n- 12-month barrel aging in French oak\n- Ripe plum, spice and round tannins""",
        "ipa": "/boˈde.ɡa a.leˈa.na el e.neˈmi.ɡo ˈmal.bek/",
        "pronunciation_lang": "es"
    },
    "luca old vine malbec 2021 75cl": {
        "description": """Grape Varietals: Malbec\nProfile: Old vine Malbec with bold structure, dry, full body.\nKey Points:\n- Oak aged in French barrels\n- Plum, mocha and firm tannins""",
        "ipa": "/ˈlu.ka oʊld vaɪn ˈmal.bek/",
        "pronunciation_lang": "es"
    },
    "bodega aleanna gran enemigo gualtallary 2019 75cl": {
        "description": """Grape Varietals: Cabernet Franc\nProfile: Precise and powerful Cabernet Franc, dry, full body.\nKey Points:\n- Hand harvested and fermented with native yeasts\n- Black fruit, graphite and fresh acid""",
        "ipa": "/boˈde.ɡa a.leˈa.na ɡɾan e.neˈmi.ɡo ɡwal.taˈʎa.ɾi/",
        "pronunciation_lang": "es"
    },
    "bodega aleanna as bravas malbec 2016 75cl": {
        "description": """Grape Varietals: Malbec\nProfile: Single vineyard Malbec from high altitude, dry, medium to full body.\nKey Points:\n- Low yields, aged in French oak\n- Blackberry, cocoa and fresh acidity.""",
        "ipa": "/boˈde.ɡa a.leˈa.na as ˈbɾa.vas ˈmal.bek/",
        "pronunciation_lang": "es"
    },
    "santa ema merlot gran reserva 2017 75cl": {
        "description": """Grape Varietals: Merlot\nProfile: Merlot with soft tannins and polish, dry, medium to full body.\nKey Points:\n- Oak-aged for complexity\n- Plum, cocoa and vanilla""",
        "ipa": "/ˈsan.ta ˈe.ma mɛɾˈlo ɡɾan ɾeˈseɾ.va/",
        "pronunciation_lang": "es"
    },
    "santa ema cabernet sauv. gran reserva 2022 75cl": {
        "description": """Grape Varietals: Cabernet Sauvignon\nProfile: Cabernet with ripe fruit and oak, dry, full body.\nKey Points:\n- Aged in oak barrels.\n- Blackcurrant, mint and toast""",
        "ipa": "/ˈsan.ta ˈe.ma ka.beɾˈne so.viˈɲon ɡɾan ɾeˈseɾ.va/",
        "pronunciation_lang": "es"
    },
    "two hands sexy beast cabernet mclaren 2022 75cl": {
        "description": """Grape Varietals: Cabernet Sauvignon\nProfile: Cabernet with spice and texture, dry, full body.\nKey Points:\n- Oak aged with bold tannins\n- Cassis, tobacco and mint""",
        "ipa": "/tu hændz ˈsɛk.si biːst ˌkæb.ərˈneɪ məˈklɛr.ən/",
        "pronunciation_lang": "en"
    },
    "woodstock mclaren vale deep sands shiraz 2021 75cl": {
        "description": """Grape Varietals: Shiraz\nProfile: Shiraz from sandy soils, dry, full body.\nKey Points:\n- Sandy terroir influences elegance\n- Red fruit, floral and spice""",
        "ipa": "/ˈwʊd.stɒk məˈklɛr.ən veɪl dip sændz ʃɪˈrɑːz/",
        "pronunciation_lang": "en"
    },
    "two hands bella's garden shiraz barossa 2020 75cl": {
        "description": """Grape Varietals: Shiraz\nProfile: Top cuvée from Barossa with finesse, dry, full body.\nKey Points:\n- Barrel aged with fine tannins\n- Dark berries, clove and toast""",
        "ipa": "/tu hændz ˈbɛ.ləz ˈɡɑːr.dən ʃɪˈrɑːz bəˈroʊ.sə/",
        "pronunciation_lang": "en"
    },
    "konrad organic marlborough pinot noir 2022 75cl": {
        "description": """Grape Varietals: Pinot Noir\nProfile: Organic Pinot Noir with purity and focus, dry, light to medium body.\nKey Points:\n- Sustainable viticulture and minimal sulfur\n- Red cherry, tea leaf and earth""",
        "ipa": "/ˈkɒn.ræd ɔːrˈɡæn.ɪk ˈmɑːrl.bər.o ˈpiː.noʊ ˈnwɑːr/",
        "pronunciation_lang": "en"
    },
    "stellenbosch reserve syrah 2021 75cl": {
        "description": """Grape Varietals: Syrah\nProfile: Peppery Syrah from premium vineyards, dry, full body.\nKey Points:\n- Oak-aged with rich texture\n- Black pepper, plum and floral lif""",
        "ipa": "/ˈstɛl.ən.bɒʃ rɪˈzɜːrv siˈrɑː/",
        "pronunciation_lang": "en"
    },
    "rust en vrede estate vineyard cabernet 2021 75cl": {
        "description": """Grape Varietals: Cabernet Sauvignon\nProfile: Single-vineyard Cabernet from estate, dry, full body.\nKey Points:\n- Oak aged, bold and pure\n- Blackcurrant, graphite and plum""",
        "ipa": "/rʌst ɛn ˈvriː.də ɪˈsteɪt ˈvɪn.jərd ˌkæb.ərˈneɪ/",
        "pronunciation_lang": "en"
    },
    "bellingham thebemardseries pinotage 2021 75cl": {
        "description": """Grape Varietals: Pinotage\nProfile: Flagship Pinotage with intense fruit and structure, dry, full body.\nKey Points:\n- Barrel aged with French and American oak\n- Blackberry, mocha and tobacco leaf""",
        "ipa": "/ˈbɛl.ɪŋ.əm ðə ˈbɜːr.nərd ˈsɪər.iːz ˈpɪn.oʊ.tɪdʒ/",
        "pronunciation_lang": "en"
    },
    "martin ray cabernet napa & sonoma 2020 75cl": {
        "description": """Grape Varietals: Cabernet Sauvignon\nProfile: Cabernet from Napa & Sonoma blend, dry, full body.\nKey Points:\n- Aged in French oak with Napa polish\n- Blackcurrant, spice and cedar""",
        "ipa": "/ˈmɑːr.tɪn reɪ ˌkæb.ərˈneɪ ˈnæ.pə ænd səˈnoʊ.mə/",
        "pronunciation_lang": "en"
    },
    "martin ray pinot noir sonoma coast 2021 75cl": {
        "description": """Grape Varietals: Pinot Noir\nProfile: Balanced Pinot with red fruit and spice, dry, medium body.\nKey Points:\n- Aged in French oak for finesse\n- Cherry, tea and rose petal""",
        "ipa": "/ˈmɑːr.tɪn reɪ ˈpiː.noʊ ˈnwɑːr səˈnoʊ.mə koʊst/",
        "pronunciation_lang": "en"
    },
    "dry creek vineyard heritage zinfandel 2020 75cl": {
        "description": """Grape Varietals: Zinfandel\nProfile: Classic Zinfandel from pioneering estate founded in 197, off-dry, full body.\nKey Points:\n- Aged in American, Hungarian and French oak\n- Bursting with blackberry, black pepper and vanilla""",
        "ipa": "/draɪ kriːk ˈvɪn.jɚd ˈhɛr.ɪ.tɪdʒ ˈzɪn.fən.del/",
        "pronunciation_lang": "en"
    },
    "jordan winery alexander valley cabernet 2018 75cl": {
        "description": """Grape Varietals: Cabernet Sauvignon\nProfile: Sonoma classic with finesse and elegance, dry, full body.\nKey Points:\n- Aged in French oak, balanced and smooth\n- Blackberry, cedar and cassis""",
        "ipa": "/ˈdʒɔːr.dən ˈwaɪ.nə.ri əˌlɛɡˈzæn.dər ˈvæ.li ˌkæb.ərˈneɪ/",
        "pronunciation_lang": "en"
    },
    "marques de mundaiz rioja reserva 2016 75cl": {
        "description": """Grape Varietals: Tempranillo\nProfile: Reserva Rioja with classic style, dry, full body.\nKey Points:\n- Aged in American and French oak\n- Cherry, vanilla and tobacco""",
        "ipa": "/marˈkes de munˈdaɪθ ˈɾjo.xa ɾeˈseɾ.βa/",
        "pronunciation_lang": "es"
    },
    "bodegas lan rioja reserva 2016 75cl": {
        "description": """Grape Varietals: Tempranillo\nProfile: Classic Rioja Reserva with aging character, dry, full body.\nKey Points:\n- Barrel aged for 12-18 months\n- Cherry, vanilla and soft tannins""",
        "ipa": "/boˈde.ɡas lan ˈɾjo.xa ɾeˈseɾ.βa/",
        "pronunciation_lang": "es"
    },
    "vega sicilia pintia 2018 75cl": {
        "description": """Grape Varietals: Tempranillo\nProfile: Bold Taro wine with depth and structure, dry, full body.\nKey Points:\n- Oak aged with bold tannins\n- Black cherry, mocha and pepper""",
        "ipa": "/ˈbe.ɡa siˈθi.lja ˈpin.tja/",
        "pronunciation_lang": "es"
    },
    "vega sicilia alion 2017 75cl": {
        "description": """Grape Varietals: Tempranillo\nProfile: Elegant and powerful Spanish red, dry, full body.\nKey Points:\n- 18 months in French oak\n- Plum, spice and graphite""",
        "ipa": "/ˈbe.ɡa siˈθi.lja aˈljon/",
        "pronunciation_lang": "es"
    },
    "borgo sanleo montepulciano doc d'abruzzo 2023 75cl": {
        "description": """Grape Varietals: Montepulciano\nProfile: DOC Montepulciano with structured tannins, dry, medium body.\nKey Points:\n- Aged in oak barrels for balance\n- Black cherry, earthy spice and structure""",
        "ipa": "/ˈbɔr.ɡo sanˈleo mon.te.pulˈtʃa.no daˈbrut.tso/",
        "pronunciation_lang": "it"
    },
    "rivera primitivo salento 2022 75cl": {
        "description": """Grape Varietals: Primitivo\nProfile: Juicy and expressive Primitivo, off-dry, medium body.\nKey Points:\n- Minimal oak and bright acidity\n- Plum, violet and oak""",
        "ipa": "/ɾiˈve.ɾa pɾi.miˈti.vo saˈlɛn.to/",
        "pronunciation_lang": "it"
    },
    "parusso langhe nebbiolo 2022 75cl": {
        "description": """Grape Varietals: Nebbiolo\nProfile: Fresh Langhe Nebbiolo with fruit and spice, dry, medium body.\nKey Points:\n- Short oak aging, vibrant style\n- Red cherry, cranberry and tea leaf""",
        "ipa": "/paˈrus.so ˈlan.ɡe neˈbjo.lo/",
        "pronunciation_lang": "it"
    },
    "parusso barolo docg 2016 75cl": {
        "description": """Grape Varietals: Nebbiolo\nProfile: Structured and classic DOCG Barolo, dry, full body.\nKey Points:\n- Aged in French oak, expressive tannins\n- Licorice, black cherry and earth""",
        "ipa": "/paˈrus.so baˈro.lo dokɡ/",
        "pronunciation_lang": "it"
    },
    "san felice chianti classico borgo 2022 75cl": {
        "description": """Grape Varietals: Sangiovese\nProfile: Fresh and bright Chianti Classica, dry, medium body.\nKey Points:\n- Fermented in stainless steel\n- Cherry, herbs and spice""",
        "ipa": "/san feˈli.tʃe ˈkjan.ti ˈkla.si.ko ˈbor.ɡo/",
        "pronunciation_lang": "it"
    },
    "il grigio san felice chianti cl. riserva 2021 75cl": {
        "description": """Grape Varietals: Sangiovese\nProfile: Riserva from high-altitude Tuscan vineyards, dry, medium to full body.\nKey Points:\n- Traditional vinification and aging\n- Violet, herbs and red cherry""",
        "ipa": "/il ˈɡri.dʒo san feˈli.tʃe ˈkjan.ti kla.si.ko riˈzer.va/",
        "pronunciation_lang": "it"
    },
    "castello di ama san lorenzo chianti g.selezione 11": {
        "description": """Grape Varietals: Sangiovese, Merlot\nProfile: Historic Chianti Gran Selezione with depth, dry, full body.\nKey Points:\n- Gran Selezione aged in French oak\n- Dried herbs, leather and dense core""",
        "ipa": "/kaˈstel.lo di ˈa.ma san loˈren.tso ˈkjan.ti ɡran se.letˈtsjo.ne/",
        "pronunciation_lang": "it"
    },
    "castello di ama l'apparita 2015 75cl": {
        "description": """Grape Varietals: Merlot\nProfile: Super Tuscan made from 100% Merlot, dry, full body.\nKey Points:\n- Fermented in oak vats, long aging\n- Silky texture, plum, and earthy cocoa""",
        "ipa": "/kaˈstel.lo di ˈa.ma lap.paˈri.ta/",
        "pronunciation_lang": "it"
    },
    "caparzo rosso di montalcino 2017 75cl": {
        "description": """Grape Varietals: Sangiovese\nProfile: Early-drinking Rosso with bright fruit, dry, full body.\nKey Points:\n- Bright and juicy style\n- Bright red fruit and herbal tone""",
        "ipa": "/kaˈpar.tso ˈros.so di mon.talˈtʃi.no/",
        "pronunciation_lang": "it"
    },
    "caparzo brunello 2018 75cl": {
        "description": """Grape Varietals: Sangiovese\nProfile: Classic Brunello with aging potential, dry, full body.\nKey Points:\n- Traditional fermentation in steel and oak\n- Sandalwood, red plum and spice""",
        "ipa": "/kaˈpar.tso bruˈnɛl.lo/",
        "pronunciation_lang": "it"
    },
    "serre nuove dell'ornellaia 2019 75cl": {
        "description": """Grape Varietals: Merlot, Cabernet Sauvignon\nProfile: Second wine of Ornellaia, structured and deep, dry, full body.\nKey Points:\n- Aged in oak and partly in cement\n- Dark cherry, vanilla and earth""",
        "ipa": "/ˈsɛr.re ˈnwɔ.ve del.lor.nelˈla.ja/",
        "pronunciation_lang": "it"
    },
    "ornellaia 2015 75cl": {
        "description": """Grape Varietals: Cabernet Sauvignon, Merlot\nProfile: Iconic Bolgheri Super Tuscan, dry, full body.\nKey Points:\n- Aged in barrique with precision\n- Black cherry, herbs and cedar""",
        "ipa": "/or.nelˈla.ja/",
        "pronunciation_lang": "it"
    },
    "caiarossa 2015 75cl": {
        "description": """Grape Varietals: Cabernet Franc, Merlot, Syrah, Sangiovese\nProfile: Super Tuscan with biodynamic approach, dry, full body.\nKey Points:\n- Fermented in concrete and oak\n- Dark cherry, tobacco and minerality""",
        "ipa": "/ka.jaˈros.sa/",
        "pronunciation_lang": "it"
    },
    "cont ugo marchesi antinori 2020 75cl": {
        "description": """Grape Varietals: Merlot\nProfile: 100% Merlot from prestigious Antinori estate, dry, full body.\nKey Points:\n- Aged in french oak barrels for 12 months\n- notes black cherry, cocoa and Mediterranean herbs""",
        "ipa": "/kont ˈu.ɡo marˈke.zi an.tiˈno.ri/",
        "pronunciation_lang": "it"
    },
    "solaia 2020 75cl": {
        "description": """Grape Varietals: Cabernet Sauvignon, Sangiovese\nProfile: Flagship Antinori Super Tuscan, dry, full body.\nKey Points:\n- Aged in new French oak barrels\n- Blackberry, herbs and tobacco""",
        "ipa": "/soˈla.ja/",
        "pronunciation_lang": "it"
    },
    "chateau musar red 1995 75cl": {
        "description": """Grape Varietals: Cabernet Sauvignon, Cinsault, Carignan\nProfile: Iconic Lebanese blend with long aging potential, dry, full body.\nKey Points:\n- Traditional winemaking with extended aging in bottle\n- Complex profile of dried fruit, earth and spice""",
        "ipa": "/ʃa.to myˈzar ʁɛd/",
        "pronunciation_lang": "fr"
    },
    "jeff carell les darons languedoc 2021 75cl": {
        "description": """Grape Varietals: Grenache, Syrah, Carignan\nProfile: Spicy, expressive Languedoc red, dry, medium to full body.\nKey Points:\n- Aged in concrete and steel\n- Dark cherry, pepper and herbs""",
        "ipa": "/ʒɛf kaˈʁɛl le da.ʁɔ̃ lɑ̃ɡ.dɔk/",
        "pronunciation_lang": "fr"
    },
    "les brulieres de beychevelle haut-medoc 2019 75cl": {
        "description": """Grape Varietals: Cabernet Sauvignon, Merlot\nProfile: Second label from Château Beychevelle, dry, medium to full body.\nKey Points:\n- Traditional Médoc winemaking with oak aging\n- Dark fruit, spice and mocha""",
        "ipa": "/le bʁyˈljɛʁ də beʃ.vɛl o me.dɔk/",
        "pronunciation_lang": "fr"
    },
    "le petit caillou by bruno-eugene borie 2016 75cl": {
        "description": """Grape Varietals: Cabernet Sauvignon, Merlot\nProfile: Accessible Saint-Julien red by Bruno Borie, dry, full body.\nKey Points:\n- Traditional Bordeaux vinification\n- Black cherry, tobacco and earth""",
        "ipa": "/lə pə.ti ka.ju baɪ bʁy.no ø.ʒɛn bo.ʁi/",
        "pronunciation_lang": "fr"
    },
    "la dame d'angludet margaux 2019 75cl": {
        "description": """Grape Varietals: Merlot, Cabernet Sauvignon\nProfile: Second wine of Angludet with good typicity, dry, medium to full body.\nKey Points:\n- Aged in oak with polished tannins\n- Cherry, spice and soft tannins""",
        "ipa": "/la dam dɑ̃ɡ.lyˈdɛ maʁ.ɡo/",
        "pronunciation_lang": "fr"
    },
    "chateau cos labory grand cru classe 2015 75cl": {
        "description": """Grape Varietals: Cabernet Sauvignon, Merlot, Cabernet Franc\nProfile: Saint-Estèphe Cru Classé with spice and muscle, dry, full body.\nKey Points:\n- Aged 16-18 months in oak\n- Blackcurrant, tobacco and grip""",
        "ipa": "/ʃa.to kos la.bo.ʁi ɡʁɑ̃ kʁy kla.se/",
        "pronunciation_lang": "fr"
    },
    "chateau franc-maillet pomerol 2018 75cl": {
        "description": """Grape Varietals: Merlot, Cabernet Franc\nProfile: Smooth and ripe Pomerol from warm vintage, dry, medium to full body.\nKey Points:\n- 12-14 months in oak barrels\n- Plum, smoke and cedar""",
        "ipa": "/ʃa.to fʁɑ̃ ma.jɛ po.mɛ.ʁɔl/",
        "pronunciation_lang": "fr"
    },
    "chateau lynch bages grand cru classe 2015 75cl": {
        "description": """Grape Varietals: Cabernet Sauvignon, Merlot\nProfile: Bold and age-worthy Pauillac, dry, full body.\nKey Points:\n- 18 months in French oak barrels\n- Dark berries, vanilla and mocha""",
        "ipa": "/ʃa.to lɛ̃ʃ baʒ ɡʁɑ̃ kʁy kla.se/",
        "pronunciation_lang": "fr"
    },
    "louis latour cote de nuits-villages 2022 75cl": {
        "description": """Grape Varietals: Pinot Noir\nProfile: Village Pinot with earthy character, dry, medium body.\nKey Points:\n- Traditional fermentation and barrel aging\n- Strawberry, rose petal and spice""",
        "ipa": "/lwi laˈtuʁ kot də nɥi vi.laʒ/",
        "pronunciation_lang": "fr"
    },
    "bellingham homestead shiraz paarl magnum 2020 1.5l": {
        "description": """Grape Varietals: Shiraz\nProfile: Magnum Shiraz with expressive depth, dry, medium to full body.\nKey Points:\n- Matured in large oak vats\n- Bold and smooth with sweet spice""",
        "ipa": "/ˈbɛl.ɪŋ.əm ˈhoʊm.stɛd ʃɪˈrɑː paːrl ˈmæɡ.nəm/",
        "pronunciation_lang": "en"
    },
    "luca old vine malbec 2019 150cl": {
        "description": """Grape Varietals: Malbec\nProfile: Old vine Malbec with bold structure, dry, full body.\nKey Points:\n- Oak aged in French barrels\n- Plum, mocha and firm tannins""",
        "ipa": "/ˈlu.ka oʊld vaɪn ˈmal.bek/",
        "pronunciation_lang": "es"
    },
    "parusso barolo bussia magnum 2018 150cl": {
        "description": """Grape Varietals: Nebbiolo\nProfile: Large format Barolo for aging, dry, full body.\nKey Points:\n- Same cuvée in larger bottle format\n- Dark fruit, leather and spice""",
        "ipa": "/paˈrus.so baˈro.lo ˈbu.sja ˈmaɲ.num/",
        "pronunciation_lang": "it"
    },
}

# Cocktail data (same as previous, included for completeness)
COCKTAIL_DATA = {
    "Pina Colada": {
        "ingredients": ["25ml Malibu", "50ml Flor de Cana 4 Years", "25ml Whipping Cream", "100ml Fresh Coconut Juice", "100ml Fresh Pineapple Juice", "10ml Coconut Syrup"],
        "preparation": "Put all ingredients into a shaker with ice cubes and shake well. Pour into a Cognac Glass.",
        "garnish": "Slice of pineapple and cherry",
        "glass": "Cognac Glass"
    },
    "Sex on the Beach": {
        "ingredients": ["60ml Tito's Vodka", "15ml Peach Liqueur", "60ml Orange Juice", "Cranberry Juice (top)"],
        "preparation": "Shake vodka, liqueur, and orange juice with ice, pour into a Highball Glass. Add new ice and top with cranberry juice.",
        "garnish": "Slice of orange",
        "glass": "Highball Glass"
    },
    "Rum and Ginger": {
        "ingredients": ["50ml Flor de Cana 12 Years", "20ml Amaretto", "10ml Lime Juice", "5 Small Fresh Ginger (no skin)", "Ginger Ale"],
        "preparation": "Muddle ginger gently, add all ingredients to a shaker with ice, shake well, and pour into a Highball Glass using a double strainer.",
        "garnish": "Slice of lime and slice of ginger",
        "glass": "Highball Glass"
    },
    "Long Island Iced Tea": {
        "ingredients": ["25ml Tito's Vodka", "25ml Bombay Sapphire", "25ml Jose Cuervo", "25ml Cointreau", "Coke (top)"],
        "preparation": "Shake all ingredients with ice, pour into a Mojito Glass. Add new ice and top with Coke.",
        "garnish": "Slice of lime",
        "glass": "Mojito Glass"
    },
    "Singapore Sling": {
        "ingredients": ["50ml Bombay Sapphire Gin", "100ml Pineapple Juice", "20ml Cherry Brandy", "1 Squeeze of Lime", "5ml Grenadine Syrup", "Coke (top)"],
        "preparation": "Shake all ingredients with ice, pour into a Highball Glass, add new ice.",
        "garnish": "Cherry and slice of pineapple",
        "glass": "Highball Glass"
    },
    "Cuba Libre": {
        "ingredients": ["25ml Flor de Cana 4 Years", "Coke"],
        "preparation": "Pour all ingredients into a Highball Glass with ice, stir well.",
        "garnish": "Slice of lime",
        "glass": "Highball Glass"
    },
    "Bloody Mary": {
        "ingredients": ["50ml Tito's Vodka", "150ml Tomato Juice", "1 Bar Spoon Tabasco Sauce", "1 Bar Spoon Worcestershire Sauce", "0.5 Espresso Spoon Horseradish Sauce", "Pinch of Salt", "Pinch of Pepper", "1 Squeeze of Lime"],
        "preparation": "Shake all ingredients with ice, strain into a Mojito Glass with ice. Add more ice.",
        "garnish": "Celery stalk, cherry tomato, pinch of pepper",
        "glass": "Mojito Glass"
    },
    "Mai Tai": {
        "ingredients": ["25ml Flor de Cana 12 Years", "25ml Flor de Cana 4 Years", "50ml Fresh Orange Juice", "50ml Fresh Pineapple Juice", "10ml Amaretto", "5ml Grenadine Syrup"],
        "preparation": "Shake all ingredients with ice, pour into a Cognac Glass with ice cubes.",
        "garnish": "Pineapple and cherry",
        "glass": "Cognac Glass"
    },
    "Caipirinha": {
        "ingredients": ["60ml Albeha Organic Cachaca", "1/2 Lime (cut into 3-4 pieces)", "3 Cappuccino Spoons Brown Sugar"],
        "preparation": "Muddle lime and brown sugar in a shaker, fill with crushed ice, pour cachaca over ice, shake 3 times quickly, pour into a Whisky Glass, add more ice.",
        "garnish": "Slice of lime",
        "glass": "Whisky Glass"
    },
    "Negroni": {
        "ingredients": ["30ml Bombay Sapphire", "30ml Campari", "30ml Martini Rosso"],
        "preparation": "Stir all ingredients with ice cubes, pour into a Whisky Glass with an ice ball. Add a bit of orange juice from garnish for flavor.",
        "garnish": "Slice of orange",
        "glass": "Whisky Glass"
    },
    "Aperol Spritz": {
        "ingredients": ["150ml Prosecco", "50ml Aperol", "Soda (top)"],
        "preparation": "Stir all ingredients with ice cubes in a Red Wine Glass, top with soda.",
        "garnish": "Slice of orange",
        "glass": "Red Wine Glass"
    },
    "Whisky Sour": {
        "ingredients": ["60ml Jack Daniel's", "40ml Lime Juice", "25ml Sugar Syrup", "Splashed Egg White", "3 Drops Angostura Bitters"],
        "preparation": "Shake all ingredients with ice, remove ice, shake again for smooth foam, pour into a Whisky Glass with an ice ball using a double strainer.",
        "garnish": "Lemon twist",
        "glass": "Whisky Glass"
    },
    "Old Fashioned": {
        "ingredients": ["60ml Woodford Reserve", "3 Drops Angostura Bitters", "2 Bar Spoons Maraschino Cherry Juice", "2 White Sugar Cubes"],
        "preparation": "Muddle sugar, cherry juice, and bitters in a mixer glass, add ice ball and whisky, stir well.",
        "garnish": "Orange twist, lemon twist, cherry",
        "glass": "Whisky Glass"
    },
    "Manhattan": {
        "ingredients": ["50ml Bulleit Rye Whisky", "15ml Martini Rosso", "3 Drops Angostura Bitters"],
        "preparation": "Stir all ingredients with ice cubes, pour into a cold/frozen Martini Glass.",
        "garnish": "Orange twist",
        "glass": "Martini Glass"
    },
    "Sangria": {
        "ingredients": ["100ml Malbec", "50ml Orange Juice", "50ml Pineapple Juice", "10ml Strawberry Syrup", "3-4 Pieces Chopped Fresh Pineapple", "3-4 Pieces Chopped Fresh Orange"],
        "preparation": "Stir all ingredients with ice cubes in a Red Wine Glass.",
        "garnish": "Thin slice of orange, fresh strawberry",
        "glass": "Red Wine Glass"
    },
    "Moscow Mule": {
        "ingredients": ["50ml Tito's Vodka", "10ml Lime Juice", "Fever-Tree Ginger Beer"],
        "preparation": "Combine vodka and lime in a copper mug, add ice cubes, stir gently, top with ginger beer.",
        "garnish": "Lime slice, mint leaves",
        "glass": "Copper Mug"
    },
    "Buenos Mojito": {
        "ingredients": ["60ml Flor de Cana 12 Years", "4 Lime Wedges", "3 Cappuccino Spoons Brown Sugar", "Mint Leaves", "Soda (top)"],
        "preparation": "Muddle brown sugar, lime wedges, and mint leaves in a Mojito Glass, fill with crushed ice, pour rum, stir well, add more ice and soda.",
        "garnish": "Slice of lime, mint leaves",
        "glass": "Mojito Glass"
    },
    "Passion Fruit Mojito": {
        "ingredients": ["60ml Flor de Cana 12 Years", "3 Lime Wedges", "3 Cappuccino Spoons Brown Sugar", "30ml Fresh Passion Fruit Juice", "Soda (top)"],
        "preparation": "Muddle brown sugar, lime wedges, and mint leaves in a Mojito Glass, pour rum, add ice, stir well, top with soda.",
        "garnish": "Slice of lime, mint leaves",
        "glass": "Mojito Glass"
    },
    "Margarita": {
        "ingredients": ["50ml Jose Cuervo Tequila or Patron Silver", "30ml Lime Juice", "20ml Sugar Syrup"],
        "preparation": "Rim a cold/frozen Cocktail Glass with lime and salt, shake all ingredients with ice, pour using a double strainer.",
        "garnish": "Slice of lime",
        "glass": "Cocktail Glass"
    },
    "Dry Martini": {
        "ingredients": ["70ml Bombay Sapphire or Tito's Vodka", "10ml Dry Vermouth"],
        "preparation": "Stir all ingredients with ice cubes, pour into a cold/frozen Martini Glass.",
        "garnish": "3 Green Olives",
        "glass": "Martini Glass"
    },
    "Dirty Martini": {
        "ingredients": ["60ml Bombay Sapphire or Tito's Vodka", "10ml Dry Vermouth", "10ml Olive Juice"],
        "preparation": "Stir all ingredients with ice cubes, pour into a cold/frozen Martini Glass using a double strainer.",
        "garnish": "3 Green Olives",
        "glass": "Martini Glass"
    },
    "Cosmopolitan": {
        "ingredients": ["50ml Tito's Vodka", "20ml Cointreau", "50ml Cranberry Juice", "1 Squeeze of Lime"],
        "preparation": "Shake all ingredients with ice cubes, pour into a cold/frozen Cocktail Glass using a double strainer.",
        "garnish": "Cherry, lime slice",
        "glass": "Cocktail Glass"
    },
    "Passion Fruit Martini": {
        "ingredients": ["50ml Tito's Vodka", "30ml Fresh Passion Fruit Juice", "15ml Passion Syrup"],
        "preparation": "Shake all ingredients with ice cubes, pour into a cold/frozen Martini Glass using a double strainer.",
        "garnish": "Slice of fresh passion fruit",
        "glass": "Martini Glass"
    },
    "Pineapple Basil Martini": {
        "ingredients": ["60ml Tito's Vodka", "100ml Pineapple Juice", "6 Basil Leaves", "25ml Lemon Juice", "15ml Sugar Syrup"],
        "preparation": "Muddle basil leaves, shake all ingredients with ice, remove ice, shake again for foam, pour into a cold/frozen Martini Glass using a double strainer.",
        "garnish": "Basil leaf",
        "glass": "Martini Glass"
    },
    "Espresso Martini": {
        "ingredients": ["50ml Tito's Vodka", "25ml Kahlua", "1 Shot Espresso Coffee", "5ml Sugar Syrup"],
        "preparation": "Shake all ingredients with ice cubes, pour into a cold/frozen Martini Glass using a double strainer.",
        "garnish": "3 Coffee Beans",
        "glass": "Martini Glass"
    },
    "Lychee Martini": {
        "ingredients": ["50ml Tito's Vodka", "25ml Lychee Liqueur", "25ml Lychee Juice", "5ml Lime Juice"],
        "preparation": "Shake all ingredients with ice cubes, pour into a cold/frozen Martini Glass using a double strainer.",
        "garnish": "Lychee",
        "glass": "Martini Glass"
    },
    "Mango Mint Cooler": {
        "ingredients": ["3 Lime Wedges", "Fresh Mango (4-5 cubes)", "10ml Mango Syrup", "Sprite (top)"],
        "preparation": "Muddle lime, mint, and mango syrup in a Mojito Glass, add cracked ice, mango cubes, top with Sprite, stir gently.",
        "garnish": "Lime slice, mint leaves",
        "glass": "Mojito Glass"
    },
    "Single Mojito": {
        "ingredients": ["4 Lime Wedges", "15ml Sugar Syrup", "Sprite and Soda (top)"],
        "preparation": "Muddle lime wedges and mint leaves in a Mojito Glass, add crushed ice, sugar syrup, Sprite, and soda, stir well.",
        "garnish": "Slice of lime, mint leaves",
        "glass": "Mojito Glass"
    },
    "Virgin Sangria": {
        "ingredients": ["70ml Fresh Pineapple Juice", "70ml Fresh Orange Juice", "10ml Strawberry Syrup", "3 Chopped Fresh Pineapple", "3 Chopped Fresh Orange", "3 Chopped Fresh Strawberry", "Soda (top)"],
        "preparation": "Stir all ingredients with ice cubes in a White Wine Glass, top with soda.",
        "garnish": "Thin slice of orange, fresh strawberry",
        "glass": "White Wine Glass"
    },
    "Virgin Pina Colada": {
        "ingredients": ["200ml Pineapple Juice", "25ml Coconut Syrup", "25ml Whipping Cream"],
        "preparation": "Blend all ingredients with crushed ice, transfer to a Cognac Glass.",
        "garnish": "Pineapple slice (triangle), 1 cherry",
        "glass": "Cognac Glass"
    },
    "Virgin Bloody Mary": {
        "ingredients": ["200ml Tomato Juice", "1 Espresso Spoon Horseradish Sauce", "Squeeze of Lime"],
        "preparation": "Combine all ingredients in a shaker with ice, shake, transfer to a Mojito Glass with ice.",
        "garnish": "Celery stalk, cherry tomato, pinch of pepper",
        "glass": "Mojito Glass"
    },
    "Strawberry, Banana, Yoghurt and Honey": {
        "ingredients": ["6 Fresh Strawberries", "1/2 Banana", "1/2 Yoghurt", "30ml Honey"],
        "preparation": "Blend all ingredients with crushed ice, pour into a Highball Glass.",
        "garnish": "Half fresh strawberry",
        "glass": "Highball Glass"
    },
    "Passion Fruit, Mango, Orange, Yoghurt and Honey": {
        "ingredients": ["50ml Fresh Passion Fruit Juice", "2 Chops Fresh Mango", "1/2 Yoghurt", "10ml Passion Syrup"],
        "preparation": "Blend all ingredients with crushed ice, pour into a Highball Glass.",
        "garnish": "Passion fruit slice",
        "glass": "Highball Glass"
    },
    "Mango, Orange, Mint, Yoghurt and Honey": {
        "ingredients": ["10 Mint Leaves", "2 Chops Fresh Mango", "1/2 Yoghurt"],
        "preparation": "Blend all ingredients with crushed ice, pour into a Highball Glass.",
        "garnish": "Fresh mango slice, mint leaves",
        "glass": "Highball Glass"
    },
    "Irish Coffee": {
        "ingredients": ["1 Shot Americano Coffee", "3 Espresso Spoons Coffee Sugar", "50ml Irish Whisky", "Whipping Cream"],
        "preparation": "Combine coffee, whisky, and sugar in a hot Latte Glass, stir well. Shake whipping cream without ice, pour slowly to create a cream float.",
        "garnish": "3 Coffee Beans",
        "glass": "Latte Glass"
    },
    "B-52": {
        "ingredients": ["10-15ml Kahlua", "10-15ml Baileys", "10-15ml Cointreau"],
        "preparation": "Pour slowly using a bar spoon to layer in a Sherry Glass (Kahlua, Baileys, Cointreau).",
        "garnish": "Serve with a straw, lighter on the side (if flames requested)",
        "glass": "Sherry Glass"
    },
    "El Caramel": {
        "ingredients": ["30ml Vodka", "10ml Caramel Syrup"],
        "preparation": "Shake all ingredients with ice, serve in a Shot Glass.",
        "garnish": "None",
        "glass": "Shot Glass"
    },
    "Lemonade": {
        "ingredients": ["40ml Lemon Juice", "8 Mint Leaves", "15ml Sugar Syrup", "2 Lemon Slices", "Soda (top)"],
        "preparation": "Add ice cubes to a Red Wine Glass, combine lemon juice, mint leaves, sugar syrup, and lemon slices, stir well, top with soda, stir again.",
        "garnish": "Lemon slice, mint leaves",
        "glass": "Red Wine Glass"
    },
    "Mezcal Margarita OTR": {
        "ingredients": ["50ml Mezcal", "20ml Cointreau"],
        "preparation": "Shake all ingredients with ice, pour into a Whisky Glass with a whisky ice cube using a double strainer.",
        "garnish": "Lime slice",
        "glass": "Whisky Glass"
    },
    "El Porno": {
        "ingredients": ["40ml El Caramel", "20ml Lime Juice", "30ml Passion Fruit Juice", "10ml Passion Fruit Syrup"],
        "preparation": "Shake all ingredients with ice, pour into a Martini Glass using a double strainer.",
        "garnish": "Fresh passion fruit bowl",
        "glass": "Martini Glass",
        "description": "Classic Porn-Star Martini using El Caramel instead of Vanilla Vodka, Passion Fruit Juice, Sweet and Sour"
    },
    "Strawberry Daiquiri": {
        "ingredients": ["50ml Flor de Cana 4 Year", "20ml Strawberry Syrup", "10ml Sugar Syrup"],
        "preparation": "Dry shake to make foam, add ice and shake well, pour into a Brandy Glass with 3-4 ice cubes using a double strainer.",
        "garnish": "Cherry",
        "glass": "Brandy Glass",
        "description": "Sweet and creamy strawberry cocktail, rum base"
    },
    "Basil Bramble": {
        "ingredients": ["50ml Bombay Sapphire Gin", "4 Basil Leaves"],
        "preparation": "Muddle basil leaves in a shaker, add all ingredients, shake with ice, pour into a Whisky Glass with a whisky ice cube using a double strainer.",
        "garnish": "Basil leaf",
        "glass": "Whisky Glass",
        "description": "Refreshing and not too strong cocktail with basil, Gin"
    }
}

# --- Keyword Aliases ---
# Maps shorter, user-friendly terms to the full keys in FNB_DATA
FNB_ALIASES = {
    "lp half": "laurent-perrier la cuvée brut 1/2 nv 37.5cl",
    "prosecco": "borgo sanlea prosecco brut doc nv 75cl",
    "giesen pinot": "giesen marlborough pinot noir 2020 75cl",
    "fantinel": "fantinel borgo tesis pinot grigio friuli 2023 75cl",
    "latour": "louis latour bourgogne chardonnay 2022 75cl",
    "mirabeau": "mirabeau en provence pure rose 2024 75cl",
    "la posta": "la posta pizzella malbec 2023 75cl",
    "woodstock cabernet": "woodstock mclaren vale cabernet 2018 75cl",
    "tenacity": "tenacity reserve old vine shiraz 2023 75cl",
    "le volte": "le volte dell'ornellaia 2021 75cl",
    "whispering angel": "chateau d esclans whispering angel rose 2023",
    "opus one": "opus one 2018 75cl",
    "tignanello": "tignanello igt 2019 75cl",
    "lp": "laurent-perrier la cuvée brut nv 75cl",
    "lp rose": "laurent-perrier cuvee rose nv 75cl",
    "lp grand siecle": "laurent-perrier grand siecle n26 nv 75cl",
    "saracco moscato": "paolo saracco moscato d'asti docg 2023 75cl",
    "alta vista torrontes": "alta vista estate premium torrontes 2023 75cl",
    "el enemigo chardonnay": "bodega aleanna el enemigo chardonnay 2022 75cl",
    "dry creek fume blanc": "dry creek vineyard fume blanc 2022 75cl",
    "santiago ruiz albarino": "santiago ruiz albarino 2022 75cl",
    "burklin wolf riesling": "dr.burklin-wolf estate riesling dry 2022 75cl",
    "sirius bordeaux blanc": "sirius bordeaux blanc 2023 75cl",
    "gerard fiou sancerre": "domaine gerard fiou sancerre blanc 2023 75cl",
    "latour chablis": "louis latour chablis chanfleure 2023 75cl",
    "elena walch pinot grigio": "elena walch pinot grigio 2022 75cl",
    "ornellaia poggio alle gazze": "ornellaia poggio alle gazze bl 2022 75cl",
    "tikal natural": "tikal natural 2021 75cl",
    "alma negra": "ernesto catena vineyards alma negra 2019 75cl",
    "el enemigo cab franc": "bodega aleanna el enemigo cabernet franc 2021 75cl",
    "el enemigo malbec": "bodega aleanna el enemigo malbec 2020 75cl",
    "luca malbec": "luca old vine malbec 2021 75cl",
    "gran enemigo gualtallary": "bodega aleanna gran enemigo gualtallary 2019 75cl",
    "as bravas malbec": "bodega aleanna as bravas malbec 2016 75cl",
    "santa ema merlot": "santa ema merlot gran reserva 2017 75cl",
    "santa ema cabernet": "santa ema cabernet sauv. gran reserva 2022 75cl",
    "two hands sexy beast": "two hands sexy beast cabernet mclaren 2022 75cl",
    "woodstock deep sands shiraz": "woodstock mclaren vale deep sands shiraz 2021 75cl",
    "two hands bellas garden": "two hands bella's garden shiraz barossa 2020 75cl",
    "konrad pinot noir": "konrad organic marlborough pinot noir 2022 75cl",
    "stellenbosch syrah": "stellenbosch reserve syrah 2021 75cl",
    "rust en vrede cabernet": "rust en vrede estate vineyard cabernet 2021 75cl",
    "bellingham pinotage": "bellingham thebemardseries pinotage 2021 75cl",
    "martin ray cabernet": "martin ray cabernet napa & sonoma 2020 75cl",
    "martin ray pinot noir": "martin ray pinot noir sonoma coast 2021 75cl",
    "dry creek zinfandel": "dry creek vineyard heritage zinfandel 2020 75cl",
    "jordan cabernet": "jordan winery alexander valley cabernet 2018 75cl",
    "marques de mundaiz rioja": "marques de mundaiz rioja reserva 2016 75cl",
    "bodegas lan rioja": "bodegas lan rioja reserva 2016 75cl",
    "vega sicilia pintia": "vega sicilia pintia 2018 75cl",
    "vega sicilia alion": "vega sicilia alion 2017 75cl",
    "borgo sanleo montepulciano": "borgo sanleo montepulciano doc d'abruzzo 2023 75cl",
    "rivera primitivo": "rivera primitivo salento 2022 75cl",
    "parusso langhe nebbiolo": "parusso langhe nebbiolo 2022 75cl",
    "parusso barolo": "parusso barolo docg 2016 75cl",
    "san felice chianti borgo": "san felice chianti classico borgo 2022 75cl",
    "il grigio chianti riserva": "il grigio san felice chianti cl. riserva 2021 75cl",
    "castello di ama san lorenzo": "castello di ama san lorenzo chianti g.selezione 11",
    "castello di ama l'apparita": "castello di ama l'apparita 2015 75cl",
    "caparzo rosso montalcino": "caparzo rosso di montalcino 2017 75cl",
    "caparzo brunello": "caparzo brunello 2018 75cl",
    "serre nuove ornellaia": "serre nuove dell'ornellaia 2019 75cl",
    "ornellaia": "ornellaia 2015 75cl",
    "caiarossa": "caiarossa 2015 75cl",
    "cont ugo antinori": "cont ugo marchesi antinori 2020 75cl",
    "solaia": "solaia 2020 75cl",
    "chateau musar red": "chateau musar red 1995 75cl",
    "jeff carell les darons": "jeff carell les darons languedoc 2021 75cl",
    "les brulieres beychevelle": "les brulieres de beychevelle haut-medoc 2019 75cl",
    "le petit caillou borie": "le petit caillou by bruno-eugene borie 2016 75cl",
    "la dame angludet margaux": "la dame d'angludet margaux 2019 75cl",
    "chateau cos labory": "chateau cos labory grand cru classe 2015 75cl",
    "chateau franc maillet pomerol": "chateau franc-maillet pomerol 2018 75cl",
    "chateau lynch bages": "chateau lynch bages grand cru classe 2015 75cl",
    "latour cote nuits villages": "louis latour cote de nuits-villages 2022 75cl",
    "bellingham homestead shiraz magnum": "bellingham homestead shiraz paarl magnum 2020 1.5l",
    "luca malbec magnum": "luca old vine malbec 2019 150cl",
    "parusso barolo bussia magnum": "parusso barolo bussia magnum 2018 150cl",
    "bread": "bread platter",
    "caviar": "oscietra caviar",
    "gq caviar": "golden queen caviar",
    "beef soup": "argentinian beef soup",
    "crab soup": "lobster and crab meat soup",
    "chorizo": "chorizo beef",
    "empanada": "beef empanada",
    "carpaccio": "beef carpaccio",
    "provoleta beef": "provoleta with beef chorizo",
    "jamon": "jamon iberico",
    "fg": "foie gras",
    "cheese": "cheese platter",
    "a salad": "arugula salad",
    "c salad": "caesar salad",
    "g salad": "greek salad",
    "burrata": "burrata & cherry tomato",
    "pork": "pork ribs",
    "lamb": "lamb chops",
    "bolognese": "spaghetti bolognese",
    "m po": "mashed potato",
    "mnc": "mac and cheese",
    "spinach": "creamed spinach",
    "chimichurri": "chimichurri sauce",
    "m sauce": "wild mushroom sauce",
    "bc sauce": "blue cheese sauce",
    "b sauce": "béarnaise sauce",
    "ff": "french fries",
    "p gratin": "potato gratin",
    "broccoli": "baby broccoli",
    "coc": "corn on cob",
    "b potato": "baked potato",
    "striploin": "new york striploin",
    "tenderloin": "filet",
    "flan": "flan caramel",
}

COCKTAIL_ALIASES = {
    "pina": "Pina Colada",
    "sex": "Sex on the Beach",
    "rum ginger": "Rum and Ginger",
    "long island": "Long Island Iced Tea",
    "sling": "Singapore Sling",
    "cuba": "Cuba Libre",
    "bloody": "Bloody Mary",
    "mai": "Mai Tai",
    "caipi": "Caipirinha",
    "spritz": "Aperol Spritz",
    "whisky sour": "Whisky Sour",
    "old fashioned": "Old Fashioned",
    "mojito": "Buenos Mojito",
    "passion mojito": "Passion Fruit Mojito",
    "margarita": "Margarita",
    "dry martini": "Dry Martini",
    "dirty martini": "Dirty Martini",
    "cosmo": "Cosmopolitan",
    "passion martini": "Passion Fruit Martini",
    "pineapple martini": "Pineapple Basil Martini",
    "espresso martini": "Espresso Martini",
    "lychee martini": "Lychee Martini",
    "mango cooler": "Mango Mint Cooler",
    "single mojito": "Single Mojito",
    "virgin sangria": "Virgin Sangria",
    "virgin pina": "Virgin Pina Colada",
    "virgin bloody": "Virgin Bloody Mary",
    "strawberry smoothie": "Strawberry, Banana, Yoghurt and Honey",
    "p smoothie": "Passion Fruit, Mango, Orange, Yoghurt and Honey",
    "m smoothie": "Mango, Orange, Mint, Yoghurt and Honey",
    "irish": "Irish Coffee",
    "b52": "B-52",
    "caramel": "El Caramel",
    "mezcal": "Mezcal Margarita OTR",
    "porno": "El Porno",
    "daiquiri": "Strawberry Daiquiri",
    "basil": "Basil Bramble",
}

# Combine all data for easier lookup
ALL_DATA = {k.lower(): v for k, v in FNB_DATA.items()}
ALL_DATA.update({k.lower(): v for k, v in COCKTAIL_DATA.items()})

ALL_ALIASES = {k.lower(): v.lower() for k, v in FNB_ALIASES.items()}

QUIZ_DATA = [
    # Sample food questions
    {"category": "food", "question": "What are the five main ingredients of the Sourdough Baguette?", "options": ["A) Flour, olive oil, salt, water, and sugar.", "B) Flour, butter, salt, water, and yeast.", "C) Flour, olive oil, salt, water, and yeast.", "D) Flour, olive oil, sugar, water, and yeast."], "correct_option_id": 2},
{"category": "food", "question": "Which of the following is NOT an ingredient in the Chimichurri sauce?", "options": ["A) Red capsicum", "B) Coriander", "C) Mint", "D) Chili flakes"], "correct_option_id": 2},
{"category": "food", "question": "What type of caviar is offered in the Vietnam & Thailand locations?", "options": ["A) Golden Queen Caviar", "B) Beluga Caviar", "C) Oscietra Caviar", "D) Imperial Mandarin Caviar"], "correct_option_id": 2},
{"category": "food", "question": "What type of caviar is offered in the Czechia & Slovakia locations?", "options": ["A) Oscietra Caviar", "B) Golden Queen Caviar", "C) Beluga Caviar", "D) Sevruga Caviar"], "correct_option_id": 1},
{"category": "food", "question": "The Golden Queen Caviar comes from which hybrid sturgeon?", "options": ["A) Beluga x Siberian", "B) Schrenckii x Dauricus", "C) Ossetra x Beluga", "D) Kaluga x Amur"], "correct_option_id": 1},
{"category": "food", "question": "What are the main ingredients of the Argentinian Beef Soup?", "options": ["A) Beef Chuck roll, carrots, celery, and bay leaves.", "B) Beef Chuck roll, potato, onion, tomato paste, and sweet paprika.", "C) Minced beef, potato, onion, and tomato paste.", "D) Beef brisket, potato, onion, and beef broth."], "correct_option_id": 1},
{"category": "food", "question": "What is the raw weight of the Chorizo Beef and Salchicha portions?", "options": ["A) 100g", "B) 120g", "C) 150g", "D) 200g"], "correct_option_id": 2},
{"category": "food", "question": "What are the dough ingredients for the Beef Empanada?", "options": ["A) Wheat flour, butter, egg, salt, sugar, and white vinegar.", "B) Wheat flour, olive oil, egg, salt, and sugar.", "C) Corn flour, butter, egg, salt, and sugar.", "D) Wheat flour, butter, milk, salt, and sugar."], "correct_option_id": 0},
{"category": "food", "question": "What is the raw weight of the Rib Eye \"À La Minute\"?", "options": ["A) 100g", "B) 120g", "C) 150g", "D) 180g"], "correct_option_id": 1},
{"category": "food", "question": "How much thinly sliced beef filet is used in the Wagyu/Beef Carpaccio?", "options": ["A) 60g", "B) 80g", "C) 100g", "D) 120g"], "correct_option_id": 1},
{"category": "food", "question": "A large Beef Tartare consists of how many grams of beef?", "options": ["A) 100g", "B) 150g", "C) 200g", "D) 250g"], "correct_option_id": 2},
{"category": "food", "question": "How much caviar is added to the Caviar Tartare?", "options": ["A) 10g", "B) 20g", "C) 30g", "D) 40g"], "correct_option_id": 2},
{"category": "food", "question": "What is the main cheese used in Provoleta?", "options": ["A) Mozzarella", "B) Cheddar", "C) Provolone", "D) Parmesan"], "correct_option_id": 2},
{"category": "food", "question": "How many grams of Jamón Ibérico are served in the Jamón Ibérico Joselito starter?", "options": ["A) 50g", "B) 70g", "C) 90g", "D) 100g"], "correct_option_id": 1},
{"category": "food", "question": "What is the cooked weight range for White Asparagus?", "options": ["A) 100g-120g", "B) 120g-150g", "C) 150g-170g", "D) 180g-200g"], "correct_option_id": 2},
{"category": "food", "question": "The Foie Gras starter is served with what accompaniments?", "options": ["A) Toasted bread and fig jam.", "B) Mashed potatoes, caramelized apples, and apple sauce.", "C) Brioche and berry compote.", "D) Mixed greens and balsamic glaze."], "correct_option_id": 1},
{"category": "food", "question": "Which cheeses are included in the Cheese Platter?", "options": ["A) Brie, Gouda, Cheddar, Blue Cheese", "B) Camembert, Comté, Grana Padano, Truffle Gouda", "C) Provolone, Manchego, Feta, Goat Cheese", "D) Swiss, Muenster, Havarti, Gorgonzola"], "correct_option_id": 1},
{"category": "food", "question": "What is the garnish for the Lobster and Crab Meat Soup?", "options": ["A) A sprinkle of paprika", "B) 1pc Chopped Shrimp", "C) A drizzle of cream", "D) Chopped parsley"], "correct_option_id": 1},
{"category": "food", "question": "The Salchicha sausage is served with what on the side?", "options": ["A) French fries", "B) A mixed green salad", "C) Mashed potatoes", "D) Chimichurri sauce"], "correct_option_id": 1},
{"category": "food", "question": "How many pieces of toasted bread are served with the El Gaucho Tartare?", "options": ["A) 4", "B) 5", "C) 6", "D) 8"], "correct_option_id": 2},
{"category": "food", "question": "What is sprinkled on top of the tomato in the Provoleta when served?", "options": ["A) Oregano", "B) Paprika", "C) A pinch of salt", "D) Black pepper"], "correct_option_id": 2},
{"category": "food", "question": "What are the ingredients of the Arugula Dressing?", "options": ["A) Balsamic vinegar, olive oil, salt, pepper, lemon juice", "B) Balsamic vinegar, pomace olive oil, extra virgin olive oil, Maldon salt, sugar, and honey.", "C) Red wine vinegar, olive oil, dijon mustard, honey", "D) Apple cider vinegar, olive oil, maple syrup, salt"], "correct_option_id": 1},
{"category": "food", "question": "How many shrimps are served in the Caesar Salad with Shrimp?", "options": ["A) 2pcs", "B) 3pcs", "C) 4pcs", "D) 5pcs"], "correct_option_id": 1},
{"category": "food", "question": "What are the main components of the Beetroot Salad?", "options": ["A) Beetroot, goat cheese, walnuts, and honey dressing.", "B) Beetroot, arugula, roasted walnuts, feta cheese, and balsamic dressing.", "C) Beetroot, spinach, almonds, and vinaigrette.", "D) Beetroot, mixed greens, pecans, and ranch dressing."], "correct_option_id": 1},
{"category": "food", "question": "The Greek Salad dressing is made of:", "options": ["A) Lemon juice, olive oil, oregano", "B) Red wine vinegar, olive oil, salt", "C) Salt, lemon juice, and extra olive oil.", "D) Balsamic vinegar, honey, olive oil"], "correct_option_id": 2},
{"category": "food", "question": "Which locations serve Tuna Tartare?", "options": ["A) Vietnam & Philippines", "B) Thailand, Czechia, & Slovakia", "C) All locations", "D) Only Bangkok"], "correct_option_id": 1},
{"category": "food", "question": "How many pieces of Seared Hokkaido Scallops are in a serving?", "options": ["A) 2", "B) 3", "C) 4", "D) 5"], "correct_option_id": 2},
{"category": "food", "question": "Australian Lobster is available in which specific locations?", "options": ["A) All of Thailand", "B) All of Vietnam", "C) Certain locations in Bangkok", "D) Czechia & Slovakia"], "correct_option_id": 2},
{"category": "food", "question": "What are the two types of oysters mentioned in the guidebook?", "options": ["A) Kumamoto and Pacific", "B) Fine de Claire and Gillardeau", "C) Blue Point and Wellfleet", "D) Olympia and Shigoku"], "correct_option_id": 1},
{"category": "food", "question": "How long are Gillardeau oysters cultivated for?", "options": ["A) 2 years", "B) 3 years", "C) 4 years", "D) 5 years"], "correct_option_id": 2},
{"category": "food", "question": "What four cuts of beef are in the classic burgers?", "options": ["A) Sirloin, Rump, Flank, Brisket", "B) Striploin, Ribeye, Filet, and Chuck roll", "C) T-Bone, Porterhouse, Skirt, Shank", "D) Topside, Silverside, Chuck, Blade"], "correct_option_id": 1},
{"category": "food", "question": "What is the weight of the beef patty in the burgers?", "options": ["A) 180g", "B) 200g", "C) 220g", "D) 250g"], "correct_option_id": 2},
{"category": "food", "question": "Fettuccine is _______ than Tagliatelle.", "options": ["A) Wider and thicker", "B) Narrower and thicker", "C) Wider and thinner", "D) Narrower and thinner"], "correct_option_id": 1},
{"category": "food", "question": "The Bolognese sauce contains how much bolognese and pomodoro sauce respectively?", "options": ["A) 100g & 100g", "B) 120g & 80g", "C) 80g & 120g", "D) 150g & 50g"], "correct_option_id": 0},
{"category": "food", "question": "The Truffle Pasta sauce includes which two truffle ingredients?", "options": ["A) Black truffle oil and white truffle paste", "B) Black truffle with mushroom and white truffle with porcini", "C) Fresh black truffle and truffle salt", "D) Truffle peelings and truffle juice"], "correct_option_id": 1},
{"category": "food", "question": "What is the weight of the Black Cod portion?", "options": ["A) 180g-200g", "B) 200g-210g", "C) 220g-230g", "D) 240g-250g"], "correct_option_id": 2},
{"category": "food", "question": "What is the raw weight of the Kurobuta/Ibérico Pork Ribs?", "options": ["A) 300g", "B) 400g", "C) 450g", "D) 500g"], "correct_option_id": 2},
{"category": "food", "question": "Australian Lamb Chops are recommended to be cooked to what doneness?", "options": ["A) Rare or above", "B) Medium-rare or above", "C) Medium or above", "D) Well-done only"], "correct_option_id": 2},
{"category": "food", "question": "The Half Boneless Grilled Chicken consists of which parts?", "options": ["A) Wing, thigh, and breast", "B) Leg, thigh, and breast", "C) Two legs and a thigh", "D) Two breasts"], "correct_option_id": 1},
{"category": "food", "question": "What is added to the Wagyu burger mix instead of chuck roll?", "options": ["A) Flank", "B) Skirt", "C) Brisket", "D) Sirloin"], "correct_option_id": 2},
{"category": "food", "question": "The classic burger patty is weighed and formed into balls of what weight?", "options": ["A) 200g", "B) 220g", "C) 240g", "D) 250g"], "correct_option_id": 1},
{"category": "food", "question": "What type of bun is used for the burgers?", "options": ["A) Brioche bun", "B) Potato bun", "C) Sesame bun", "D) Ciabatta bun"], "correct_option_id": 2},
{"category": "food", "question": "Which brand of horseradish is used for the horseradish sauce?", "options": ["A) Heinz", "B) French's", "C) Colman's", "D) Maille"], "correct_option_id": 2},
{"category": "food", "question": "The Blue Cheese Sauce is available in which locations?", "options": ["A) All locations", "B) Vietnam & Thailand", "C) Czechia & Slovakia", "D) Only Philippines"], "correct_option_id": 1},
{"category": "food", "question": "What are the ingredients of the Red Wine Sauce?", "options": ["A) Brown sauce, red wine, shallots, butter", "B) Red wine, beef broth, carrots, celery", "C) Brown sauce, butter and red wine.", "D) Red wine, port, onions, garlic"], "correct_option_id": 2},
{"category": "food", "question": "What is the raw portion weight for French Fries?", "options": ["A) 150g", "B) 180g", "C) 200g", "D) 220g"], "correct_option_id": 2},
{"category": "food", "question": "What are the ingredients for the Mimosa topping on the Mac and Cheese?", "options": ["A) Bread crumbs, butter, parmesan cheese, paprika", "B) Bread crumbs, butter, cheese powder, salt, paprika and roasted sesame seed.", "C) Panko, butter, garlic powder, parsley", "D) Crushed crackers, melted butter, cheddar cheese"], "correct_option_id": 1},
{"category": "food", "question": "What type of mushrooms are used in the Sautéed Mushrooms side dish?", "options": ["A) Portobello", "B) Shiitake", "C) Swiss brown champignons", "D) Cremini"], "correct_option_id": 2},
{"category": "food", "question": "What is the size of the corn pieces in the Corn on Cob side dish?", "options": ["A) 2cm", "B) 3cm", "C) 4cm", "D) 5cm"], "correct_option_id": 2},
{"category": "food", "question": "The sour cream for the Baked Potato is made with what brand of cream cheese?", "options": ["A) Kraft", "B) Philadelphia", "C) Tillamook", "D) Anchor"], "correct_option_id": 1},
{"category": "food", "question": "The Oven Baked Black Cod is served with what side dishes?", "options": ["A) French fries and coleslaw", "B) Sautéed spring vegetables and mashed potatoes", "C) Rice and steamed broccoli", "D) Arugula salad and grilled asparagus"], "correct_option_id": 1},
{"category": "food", "question": "What is added to the BBQ sauce to make it Spicy BBQ sauce?", "options": ["A) Chili sauce, chili flakes and tabasco", "B) Cayenne pepper and paprika", "C) Jalapenos and sriracha", "D) Habanero sauce and black pepper"], "correct_option_id": 0},
{"category": "food", "question": "Truffle Fries are tossed with black truffle paste, white truffle oil, and what two cheeses?", "options": ["A) Parmesan powder and grated Grana Padano", "B) Cheddar powder and grated Pecorino", "C) Blue cheese crumbles and grated Asiago", "D) Mozzarella powder and grated Provolone"], "correct_option_id": 0},
{"category": "food", "question": "The cream sauce for Mac and Cheese is thickened with what?", "options": ["A) Cornstarch", "B) A roux (butter flour)", "C) Egg yolk", "D) Potato starch"], "correct_option_id": 1},
{"category": "food", "question": "Are all meat products at El Gaucho Halal certified?", "options": ["A) Yes", "B) No", "C) Only the beef", "D) Only in certain countries"], "correct_option_id": 0},
{"category": "food", "question": "Where does El Gaucho's U.S. beef come from?", "options": ["A) Texas", "B) California", "C) Omaha, Nebraska", "D) Kansas City"], "correct_option_id": 2},
{"category": "food", "question": "For how many days are the cattle for U.S. beef switched to a grain-fed diet?", "options": ["A) 150 days", "B) 180 days", "C) 210 days", "D) 240 days"], "correct_option_id": 2},
{"category": "food", "question": "The Australian Wagyu beef herd is derived from which bloodline?", "options": ["A) Akaushi", "B) Tajima", "C) Shimane", "D) Tottori"], "correct_option_id": 1},
{"category": "food", "question": "Where does El Gaucho's Japanese A5 Wagyu come from?", "options": ["A) Kobe", "B) Miyazaki", "C) Hokkaido", "D) Kagoshima"], "correct_option_id": 1},
{"category": "food", "question": "The USDA grading system for beef has which three quality categories?", "options": ["A) Good, Better, Best", "B) Prime, Choice, and Select.", "C) Standard, Select, Choice", "D) A, AA, AAA"], "correct_option_id": 1},
{"category": "food", "question": "The Rib Eye steak is taken from which part of the cattle?", "options": ["A) The lower back", "B) The leg", "C) The upper rib cage area", "D) The shoulder"], "correct_option_id": 2},
{"category": "food", "question": "A Porterhouse steak is different from a T-Bone because it has:", "options": ["A) A smaller filet portion", "B) A larger filet portion", "C) No bone", "D) More marbling"], "correct_option_id": 1},
{"category": "food", "question": "What is the key difference between a Tomahawk and a Bone-in Rib Eye?", "options": ["A) The type of muscle", "B) The marbling score", "C) The length of the bone", "D) The aging process"], "correct_option_id": 2},
{"category": "food", "question": "Where does El Gaucho's Atlantic Salmon come from?", "options": ["A) Scotland", "B) Norway", "C) Canada", "D) Chile"], "correct_option_id": 1},
{"category": "food", "question": "The Spinalis muscle in a Rib Eye steak is also known as what?", "options": ["A) The eye", "B) The cap", "C) The tail", "D) The heart"], "correct_option_id": 1},
{"category": "food", "question": "When should two flags be used on a steak?", "options": ["A) For all well-done steaks", "B) For all Wagyu steaks", "C) When there are many steaks on the same table", "D) For all USDA Prime steaks"], "correct_option_id": 2},
{"category": "food", "question": "The Dulce De Leche dessert is served with what flavor of ice cream?", "options": ["A) Chocolate", "B) Strawberry", "C) Vanilla", "D) Caramel"], "correct_option_id": 2},
{"category": "food", "question": "What are the ingredients for the Flan Caramel?", "options": ["A) Milk, Egg, Sugar, Cream, Vanilla", "B) Milk, Egg Yolk, White Sugar, Whipping Cream, Vanilla Extract.", "C) Condensed Milk, Evaporated Milk, Egg Yolks, Sugar", "D) Cream, Sugar, Egg Yolks, Vanilla Bean"], "correct_option_id": 1},
{"category": "food", "question": "The cheesecake sauce in Vietnam, Thailand & Philippines is made with:", "options": ["A) Strawberries, raspberries, sugar", "B) Blueberries, frozen mixed berries, honey, balsamic and sugar.", "C) Mango, passionfruit, sugar", "D) Chocolate and caramel"], "correct_option_id": 1},
{"category": "food", "question": "What is an Affogato?", "options": ["A) Chocolate ice cream with a shot of espresso", "B) Vanilla ice cream with a shot of liqueur", "C) Vanilla Ice Cream with 1 shot of espresso", "D) Coffee-flavored ice cream"], "correct_option_id": 2},
{"category": "food", "question": "What brand of chocolate is used in the Homemade Chocolate Cake in Vietnam, Thailand & Philippines?", "options": ["A) Callebaut", "B) Valrhona", "C) Hershey's", "D) Ghirardelli"], "correct_option_id": 1},
{"category": "food", "question": "The ice cream scoops in Czechia & Slovakia are how many grams?", "options": ["A) 90g", "B) 100g", "C) 110g", "D) 120g"], "correct_option_id": 1},
{"category": "food", "question": "The Dulce De Leche sauce is made by slowly cooking milk with baking soda, sugar, and what else?", "options": ["A) Cinnamon", "B) Vanilla extract", "C) Lemon zest", "D) Nutmeg"], "correct_option_id": 1},
{"category": "food", "question": "What is \"Heisse Liebe\"?", "options": ["A) Chocolate lava cake", "B) Apple strudel with cream", "C) Vanilla Ice Cream with wild hot berries", "D) A type of cheesecake"], "correct_option_id": 2},
{"category": "food", "question": "Which locations serve the Homemade Apple Cake?", "options": ["A) Vietnam & Thailand", "B) Philippines", "C) Czechia & Slovakia", "D) All locations"], "correct_option_id": 2},
{"category": "food", "question": "Which of the following is listed as an allergen in the Bread and Butter?", "options": ["A) Nuts", "B) Soya", "C) Cereals/gluten", "D) Fish"], "correct_option_id": 2},
{"category": "food", "question": "The Beef Empanada contains which allergens?", "options": ["A) Eggs, Milk, Cereals/gluten, Garlic", "B) Soya, Celery, Mustard, Sulphur dioxide", "C) Peanuts, Nuts, Fish, Crustaceans", "D) Eggs, Soya, Milk, Celery, Sulphur dioxide, Cereals/gluten, Garlic"], "correct_option_id": 3},
{"category": "food", "question": "Does the Provoleta contain milk as an allergen?", "options": ["A) Yes", "B) No", "C) Only the one with chorizo", "D) Only the one with salchicha"], "correct_option_id": 0},
{"category": "food", "question": "The Caesar Salad contains which of the following allergens?", "options": ["A) Peanuts", "B) Mollusks", "C) Fish", "D) Soya"], "correct_option_id": 2},
{"category": "food", "question": "Which seafood starter contains mollusks as an allergen?", "options": ["A) Salmon Tartare", "B) Scallops", "C) Tiger Prawn", "D) Smoked Salmon"], "correct_option_id": 1},
{"category": "food", "question": "The Truffle Tagliatelle contains which of these allergens?", "options": ["A) Fish", "B) Peanuts", "C) Milk", "D) Soya"], "correct_option_id": 2},
{"category": "food", "question": "Do the classic burgers contain eggs as an allergen?", "options": ["A) Yes, via the sesame bun ingredients.", "B) No", "C) Only the Wagyu burger", "D) The PDF does not specify"], "correct_option_id": 0},
{"category": "food", "question": "The Pork Ribs contain which allergens?", "options": ["A) Soya, Mustard, Sulphur dioxide, Cereals/gluten", "B) Milk, Eggs, Fish, Nuts", "C) Celery, Peanuts, Sesame seeds", "D) Crustaceans, Mollusks"], "correct_option_id": 0},
{"category": "food", "question": "The Potato Gratin contains which of the following allergens?", "options": ["A) Milk, Celery, Sulphur dioxide, Cereals/gluten", "B) Eggs, Soya, Fish", "C) Nuts, Peanuts, Sesame", "D) Mustard, Lupin"], "correct_option_id": 0},
{"category": "food", "question": "Does the Chimichurri sauce contain garlic as an allergen?", "options": ["A) Yes", "B) No", "C) Only in some locations", "D) The PDF does not specify"], "correct_option_id": 0},
{"category": "food", "question": "The Bernaise Sauce contains which two major allergens?", "options": ["A) Eggs and Milk", "B) Soya and Fish", "C) Nuts and Gluten", "D) Mustard and Celery"], "correct_option_id": 0},
{"category": "food", "question": "What does FIFO stand for?", "options": ["A) First In, Fast Out", "B) First In, First Out", "C) Fast In, Fast Out", "D) Food In, Food Out"], "correct_option_id": 1},
{"category": "food", "question": "What is the first step in the recommended hand-washing procedure?", "options": ["A) Apply Soap", "B) Wet hands and wrists", "C) Rinse hands", "D) Wash for 20 seconds"], "correct_option_id": 1},
{"category": "food", "question": "What is the purpose of 'cold chain management'?", "options": ["A) To cook food faster", "B) To make food taste better", "C) To keep food cold, fresh, and prevent spoilage.", "D) To reduce electricity costs."], "correct_option_id": 2},
{"category": "food", "question": "What is the correct procedure for handling delicate tomatoes like Honig or Queen Hokkaido?", "options": ["A) Pre-pick and store them in small containers for faster service.", "B) Wash them all at the beginning of the shift.", "C) Only take and wash them when an order is placed.", "D) Remove the green stems for better presentation."], "correct_option_id": 2},
{"category": "food", "question": "Which premium tomato variety is available in Vietnam?", "options": ["A) Honig Tomaten", "B) Amela Tomatoes", "C) Queen Hokkaido Tomatoes", "D) La Palma Tomatoes"], "correct_option_id": 2},
{"category": "food", "question": "What is the shelf life of the Red Wine Vinegar Mignonette for oysters?", "options": ["A) 2 Days", "B) 3 Days", "C) 5 Days", "D) 7 Days"], "correct_option_id": 2},
{"category": "food", "question": "The garlic butter for the Bread Platter contains all of the following EXCEPT:", "options": ["A) Butter", "B) Parsley", "C) Tabasco", "D) Olive oil"], "correct_option_id": 3},
{"category": "food", "question": "What is the portion size for the Australian Lamb Chops?", "options": ["A) 200g", "B) 250g", "C) 300g", "D) 350g"], "correct_option_id": 2},
{"category": "food", "question": "What is the defining characteristic of Ibérico pork's flavor, according to the guide?", "options": ["A) A sweet and smoky taste", "B) A taste similar to olive oil mixed with a nutty taste", "C) A very lean and mild flavor", "D) A spicy and gamy flavor"], "correct_option_id": 1},
{"category": "food", "question": "What is the meat in the lamb rack called?", "options": ["A) Sirloin muscle", "B) Rib eye muscle", "C) Tenderloin muscle", "D) Loin muscle"], "correct_option_id": 1},
{"category": "food", "question": "What type of water is used in the Red Wine Vinegar Mignonette?", "options": ["A) Tap Water", "B) Sparkling Water", "C) Filtered Water", "D) Mineral Water"], "correct_option_id": 2},
{"category": "food", "question": "Which pork is used for the pork ribs in the Bangkok (BKK) locations?", "options": ["A) Ibérico", "B) Duroc", "C) Berkshire (Kurobuta)", "D) Mangalitsa"], "correct_option_id": 2},
{"category": "food", "question": "Which side dish contains nuts as an allergen?", "options": ["A) French Fries", "B) Mashed Potato", "C) The document does not list any side dish with a nut allergen.", "D) Mac and Cheese"], "correct_option_id": 2},
{"category": "food", "question": "Does the Hot Brownie dessert contain nuts?", "options": ["A) Yes", "B) No, but it contains eggs and milk", "C) The allergen chart does not list nuts as an allergen for this item.", "D) The allergen chart indicates Peanuts, but not Nuts."], "correct_option_id": 2},
{"category": "food", "question": "What is the ideal serving temperature for a light-bodied white wine like Pinot Grigio?", "options": ["20-22°C (68-72°F)", "15-18°C (59-64°F)", "7-10°C (45-50°F)", "0-2°C (32-36°F)"], "correct_option_id": 2},

    # Sample wine questions
    {"category": "wine", "question": "What is the ideal serving temperature for a light-bodied white wine like Pinot Grigio?", "options": ["20-22°C (68-72°F)", "15-18°C (59-64°F)", "7-10°C (45-50°F)", "0-2°C (32-36°F)"], "correct_option_id": 2},
{"category": "wine", "question": "When presenting a bottle of wine to a guest, what should you do?", "options": ["Point the bottle at the guest", "State the winery, grape variety, and vintage", "Open the bottle before you get to the table", "Shake the bottle to mix the sediments"], "correct_option_id": 1},
{"category": "wine", "question": "What is the primary reason for decanting an older red wine?", "options": ["To make the wine colder", "To separate the wine from any sediment", "To increase the wine's alcohol content", "To make the bottle look more impressive"], "correct_option_id": 1},
{"category": "wine", "question": "A customer asks for a full-bodied red wine. Which of the following would be a suitable recommendation?", "options": ["Sauvignon Blanc", "Pinot Noir", "Cabernet Sauvignon", "Prosecco"], "correct_option_id": 2},
{"category": "wine", "question": "How should a standard glass of still wine be poured for service?", "options": ["To the brim", "About half-full", "One-quarter full", "Depends on the price of the wine"], "correct_option_id": 1},
{"category": "wine", "question": "What does the term 'tannin' in red wine refer to?", "options": ["The sweetness of the wine", "The level of acidity", "A drying sensation in the mouth", "The fizziness of the wine"], "correct_option_id": 2},
{"category": "wine", "question": "When opening a bottle of sparkling wine, what is the safest technique?", "options": ["Point the cork away from people and hold it securely while twisting the bottle", "Shake the bottle vigorously before opening", "Use a corkscrew to pull the cork out quickly", "Aim for a loud 'pop' sound for dramatic effect"], "correct_option_id": 0},
{"category": "wine", "question": "A customer finds their wine 'corked'. What is the appropriate action?", "options": ["Tell them that's how the wine is supposed to taste", "Offer to bring them the same bottle, opened again", "Apologize, remove the bottle, and offer a new bottle or the wine list", "Filter the wine through a cloth"], "correct_option_id": 2},
{"category": "wine", "question": "What is a key advantage of selling wine by the glass?", "options": ["It's always more profitable than selling by the bottle", "It allows guests to try different wines and pair them with courses", "It requires less staff training", "It eliminates wine spoilage"], "correct_option_id": 1},
{"category": "wine", "question": "Which of these is a classic food pairing for Sauvignon Blanc?", "options": ["Grilled steak", "Goat cheese", "Chocolate cake", "Spicy curry"], "correct_option_id": 1},
{"category": "wine", "question": "The term 'vintage' on a wine label refers to what?", "options": ["The year the winery was founded", "The year the grapes were harvested", "A special, high-quality batch", "The date the wine was bottled"], "correct_option_id": 1},
{"category": "wine", "question": "What is the correct order of service when pouring wine for a table?", "options": ["Serve the host first, then clockwise", "Serve men first, then women", "Serve guests first, with the host being served last", "Serve whoever is closest to you first"], "correct_option_id": 2},
{"category": "wine", "question": "A customer wants a 'crisp and refreshing' white wine. Which grape would you suggest?", "options": ["Chardonnay aged in oak", "Viognier", "Sauvignon Blanc", "Gewürztraminer"], "correct_option_id": 2},
{"category": "wine", "question": "How should leftover wine offered by the glass be preserved overnight?", "options": ["Leave the bottle open on the counter", "Use a vacuum pump or inert gas system and refrigerate", "Put the cork back in and leave it at room temperature", "Freeze the remaining wine"], "correct_option_id": 1},
{"category": "wine", "question": "What is 'terroir'?", "options": ["A type of grape", "A winemaking technique", "The natural environment of the vineyard, including soil, climate, and topography", "The French word for 'terror'"], "correct_option_id": 2},
{"category": "wine", "question": "Which glass shape is best for preserving the bubbles in sparkling wine?", "options": ["A wide-rimmed coupe", "A standard red wine glass", "A tall, narrow flute", "A stemless tumbler"], "correct_option_id": 2},
{"category": "wine", "question": "What is the main grape of Burgundy's red wines?", "options": ["Cabernet Sauvignon", "Merlot", "Syrah", "Pinot Noir"], "correct_option_id": 3},
{"category": "wine", "question": "When a guest orders a bottle, who should be offered the first taste to approve the wine?", "options": ["The person who ordered the wine", "The oldest person at the table", "The server", "Any guest at the table"], "correct_option_id": 0},
{"category": "wine", "question": "'Legs' or 'tears' on the inside of a wine glass indicate what?", "options": ["The wine's quality", "The wine's age", "The level of alcohol or sugar", "The wine has gone bad"], "correct_option_id": 2},
{"category": "wine", "question": "A good way to upsell from a 'house' wine to a more premium option is to...", "options": ["Say the house wine is not very good", "Highlight a wine with a unique story or from a prestigious region that shares characteristics they'll enjoy", "Refuse to sell the house wine", "Offer the more expensive wine for the same price"], "correct_option_id": 1},
{"category": "wine", "question": "What is the ideal storage condition for most wines?", "options": ["Upright in a warm, bright room", "On its side in a cool, dark place with constant temperature", "In the refrigerator for several months", "On top of the kitchen counter for easy access"], "correct_option_id": 1},
{"category": "wine", "question": "What are the three main grape varieties used to make Champagne?", "options": ["Sauvignon Blanc, Riesling, Pinot Grigio", "Chardonnay, Pinot Noir, Pinot Meunier", "Cabernet Sauvignon, Merlot, Syrah", "Zinfandel, Malbec, Grenache"], "correct_option_id": 1},
{"category": "wine", "question": "A wine that smells like wet cardboard or a damp basement is likely suffering from what fault?", "options": ["Oxidation", "Cork taint (TCA)", "Sulphur", "Heat damage"], "correct_option_id": 1},
{"category": "wine", "question": "Which region in France is famous for Sauvignon Blanc?", "options": ["Bordeaux", "Burgundy", "The Loire Valley", "The Rhône Valley"], "correct_option_id": 2},
{"category": "wine", "question": "How can you describe acidity in wine to a customer?", "options": ["'It's the sweetness you taste on the tip of your tongue.'", "'It's the drying feeling on your gums.'", "'It makes your mouth water and gives the wine a refreshing quality.'", "'It's the alcoholic warmth in the back of your throat.'"], "correct_option_id": 2},
{"category": "wine", "question": "What type of wine is Port?", "options": ["A light-bodied dry red wine", "A sparkling white wine", "A fortified sweet red wine", "A dry rosé wine"], "correct_option_id": 2},
{"category": "wine", "question": "What is the main difference between Old World (e.g., France, Italy) and New World (e.g., USA, Australia) wines?", "options": ["Old World wines are always better", "New World wines tend to be more fruit-forward, while Old World wines are often more earthy and mineral-driven", "Old World wines are red and New World wines are white", "There is no difference"], "correct_option_id": 1},
{"category": "wine", "question": "If a customer is having a rich, fatty dish like duck confit, what kind of wine would you recommend?", "options": ["A light white wine with low acidity", "A red wine with good acidity and tannins, like Pinot Noir", "A very sweet dessert wine", "Any sparkling wine"], "correct_option_id": 1},
{"category": "wine", "question": "What does 'brut' on a Champagne label indicate?", "options": ["That the wine is very sweet", "That the wine is red", "That the wine is dry", "That the wine is from a specific village"], "correct_option_id": 2},
{"category": "wine", "question": "Which of these is NOT a primary grape of Bordeaux?", "options": ["Merlot", "Cabernet Sauvignon", "Syrah", "Cabernet Franc"], "correct_option_id": 2},
{"category": "wine", "question": "When serving a bottle of wine, which side of the guest should you pour from?", "options": ["The left side", "The right side", "From behind the guest", "It doesn't matter"], "correct_option_id": 1},
{"category": "wine", "question": "What does 'non-vintage' (NV) on a sparkling wine label mean?", "options": ["The wine is a blend of grapes from multiple years", "The wine has no alcohol", "The wine is of inferior quality", "The grapes were harvested this year"], "correct_option_id": 0},
{"category": "wine", "question": "A wine described as 'oaky' or 'buttery' has likely been...", "options": ["Aged in stainless steel tanks", "Aged or fermented in oak barrels", "Fortified with brandy", "Exposed to too much sunlight"], "correct_option_id": 1},
{"category": "wine", "question": "Which country is Malbec famously associated with?", "options": ["Spain", "Italy", "South Africa", "Argentina"], "correct_option_id": 3},
{"category": "wine", "question": "What is the process of 'riddling' used for in sparkling wine production?", "options": ["Adding sugar to the wine", "Gradually moving sediment into the neck of the bottle", "Crushing the grapes", "Filtering the wine"], "correct_option_id": 1},
{"category": "wine", "question": "If a red wine appears slightly brownish at the rim, it is likely...", "options": ["Very young", "Showing signs of age", "Spoiled", "Low in alcohol"], "correct_option_id": 1},
{"category": "wine", "question": "What is the primary characteristic of a Riesling from Germany?", "options": ["High tannin and full body", "High acidity and aromatic, often with sweetness", "Oaky and buttery notes", "Low acidity and a savory flavor"], "correct_option_id": 1},
{"category": "wine", "question": "When a customer asks for a recommendation, what is the first question you should ask?", "options": ["'How much do you want to spend?'", "'What do you normally enjoy drinking?' or 'Are you looking for red or white?'", "'Are you the designated driver?'", "'Do you want our most expensive bottle?'"], "correct_option_id": 1},
{"category": "wine", "question": "What is the main grape variety in the wines of Sancerre and Pouilly-Fumé?", "options": ["Chardonnay", "Sauvignon Blanc", "Chenin Blanc", "Melon de Bourgogne"], "correct_option_id": 1},
{"category": "wine", "question": "The 'body' of a wine refers to...", "options": ["The shape of the bottle", "The intensity of the aroma", "The perceived weight and richness in the mouth", "The age of the wine"], "correct_option_id": 2},
{"category": "wine", "question": "Which Italian wine is famously made from the Nebbiolo grape?", "options": ["Chianti Classico", "Pinot Grigio", "Barolo", "Prosecco"], "correct_option_id": 2},
{"category": "wine", "question": "Why is it important to wipe the rim of the bottle after pouring each glass?", "options": ["To make the bottle shiny", "To prevent drips", "To cool down the wine", "It is not important"], "correct_option_id": 1},
{"category": "wine", "question": "What is rosé wine?", "options": ["A mix of red and white wine", "White wine with red food coloring", "Wine made from red grapes where the skin contact is limited", "Wine made from pink grapes"], "correct_option_id": 2},
{"category": "wine", "question": "A guest says they don't like 'sour' wines. What wine characteristic are they likely sensitive to?", "options": ["Tannin", "Sugar", "Alcohol", "Acidity"], "correct_option_id": 3},
{"category": "wine", "question": "In which country would you find the wine region of Rioja?", "options": ["Portugal", "France", "Spain", "Italy"], "correct_option_id": 2},
{"category": "wine", "question": "What does 'DOCG' on an Italian wine label signify?", "options": ["A simple table wine", "The highest level of quality assurance for Italian wines", "A sweet dessert wine", "A wine made for export only"], "correct_option_id": 1},
{"category": "wine", "question": "What is the purpose of the 'punt' or indentation at the bottom of a wine bottle?", "options": ["It is purely decorative", "It helps collect sediment and adds strength to the bottle", "It indicates the quality of the wine", "It makes the bottle look like it contains more wine"], "correct_option_id": 1},
{"category": "wine", "question": "A customer is looking for a good value, fruity red wine. Which region might you suggest a wine from?", "options": ["Burgundy, France", "Napa Valley, USA", "Central Valley, Chile", "Bordeaux, France"], "correct_option_id": 2},
{"category": "wine", "question": "What is the main grape used in the Northern Rhône Valley for red wines like Hermitage and Côte-Rôtie?", "options": ["Grenache", "Pinot Noir", "Syrah", "Cabernet Sauvignon"], "correct_option_id": 2},
{"category": "wine", "question": "What's the main flavor difference between a Chardonnay from Chablis and one from California?", "options": ["Chablis is typically oaked and buttery, California is unoaked and crisp", "Chablis is unoaked with high acidity and minerality, California is often oaked with ripe fruit flavors", "There is no difference", "Chablis is always sweet, California is always dry"], "correct_option_id": 1},
{"category": "wine", "question": "What is the standard size of a wine bottle?", "options": ["500ml", "750ml", "1000ml (1 litre)", "1.5 litres"], "correct_option_id": 1},
{"category": "wine", "question": "Which of these is a famous wine region in Australia?", "options": ["Marlborough", "Stellenbosch", "Barossa Valley", "Mendoza"], "correct_option_id": 2},
{"category": "wine", "question": "If a white wine is deep golden in color, it might indicate...", "options": ["That the wine is very young and fresh", "That the wine is low in alcohol", "That the wine is older, has been aged in oak, or is a sweet wine", "That the wine is a Sauvignon Blanc"], "correct_option_id": 2},
{"category": "wine", "question": "A screw cap on a bottle of wine indicates...", "options": ["The wine is of low quality", "A closure that is excellent at preventing oxidation and cork taint", "The wine is meant for aging for decades", "The wine is from France"], "correct_option_id": 1},
{"category": "wine", "question": "What is the primary grape of Beaujolais?", "options": ["Pinot Noir", "Gamay", "Syrah", "Cabernet Franc"], "correct_option_id": 1},
{"category": "wine", "question": "The ideal serving temperature for a full-bodied red wine like Cabernet Sauvignon is?", "options": ["Heavily chilled (4-6°C / 39-43°F)", "Slightly chilled (12-14°C / 54-57°F)", "Room temperature (15-18°C / 59-64°F)", "Warm (20-22°C / 68-72°F)"], "correct_option_id": 2},
{"category": "wine", "question": "What is the key to a successful food and wine pairing?", "options": ["Always pairing red wine with red meat and white wine with fish", "Matching the intensity of the food with the intensity of the wine", "Choosing the most expensive wine on the list", "Ignoring the food and just drinking what you like"], "correct_option_id": 1},
{"category": "wine", "question": "Where is the Marlborough region, famous for Sauvignon Blanc, located?", "options": ["Australia", "South Africa", "California", "New Zealand"], "correct_option_id": 3},
{"category": "wine", "question": "If you decant a young, tannic red wine, what is the main goal?", "options": ["To remove sediment", "To aerate the wine, softening the tannins and opening up the aromas", "To make it taste older", "To chill the wine down"], "correct_option_id": 1},
{"category": "wine", "question": "What is 'sommelier' the French term for?", "options": ["Grape grower", "Winemaker", "Wine steward or wine professional in a restaurant", "Barrel maker"], "correct_option_id": 2},
{"category": "wine", "question": "How many standard 125ml glasses of wine can you get from a 750ml bottle?", "options": ["4", "5", "6", "7"], "correct_option_id": 2},
{"category": "wine", "question": "Which of these describes a wine that has been oxidized?", "options": ["Fresh, fruity, and vibrant", "Dull in color with nutty, stale aromas like bruised apple", "Smells like rotten eggs", "Has a fizzy character when it should be still"], "correct_option_id": 1},
{"category": "wine", "question": "What is the main white grape of Burgundy?", "options": ["Sauvignon Blanc", "Riesling", "Chardonnay", "Viognier"], "correct_option_id": 2},
{"category": "wine", "question": "A customer wants a sweet wine for dessert. What would be a classic recommendation?", "options": ["Brut Champagne", "Sancerre", "Sauternes", "Chianti"], "correct_option_id": 2},
{"category": "wine", "question": "The term 'cuvée' can refer to...", "options": ["A specific blend or batch of wine", "The cork used to seal the bottle", "The cellar where wine is aged", "A type of grape press"], "correct_option_id": 0},
{"category": "wine", "question": "Why should you hold a wine glass by the stem?", "options": ["It looks more elegant", "To prevent your hand from warming the wine and to avoid smudging the bowl", "It provides a better grip", "There is no reason; you can hold it by the bowl"], "correct_option_id": 1},
{"category": "wine", "question": "What is the process of alcoholic fermentation?", "options": ["Adding acid to grape juice", "Yeast converting sugar into alcohol and carbon dioxide", "Aging wine in barrels", "Chilling juice to prevent spoilage"], "correct_option_id": 1},
{"category": "wine", "question": "Which country is renowned for producing high-quality Pinotage?", "options": ["Chile", "Argentina", "South Africa", "Australia"], "correct_option_id": 2},
{"category": "wine", "question": "If a wine list is organized by grape variety, this is an example of what kind of organization?", "options": ["By region (geographical)", "By style or varietal", "By price", "By food pairing"], "correct_option_id": 1},
{"category": "wine", "question": "What is a 'vertical tasting'?", "options": ["Tasting different wines from the same producer and region", "Tasting the same wine from different vintages", "Tasting wines standing up", "Tasting wines from different countries"], "correct_option_id": 1},
{"category": "wine", "question": "What does 'Appellation d'Origine Contrôlée' (AOC) in France regulate?", "options": ["Only the price of the wine", "The geographical origin, grape varieties, and production methods", "The alcohol content of the wine", "The design of the wine label"], "correct_option_id": 1},
{"category": "wine", "question": "A guest asks for something 'not too dry'. What style of wine are they looking for?", "options": ["A wine with high tannins", "A wine with high acidity", "A wine with some noticeable sweetness (off-dry)", "A wine with low alcohol"], "correct_option_id": 2},
{"category": "wine", "question": "Zinfandel is a grape variety most famously associated with which region?", "options": ["France", "Italy", "California, USA", "Spain"], "correct_option_id": 2},
{"category": "wine", "question": "What is the ideal way to respond if a guest asks for a wine you've never heard of?", "options": ["Pretend you know it and make something up", "Tell them it probably isn't any good", "Honestly say you're not familiar with it, and offer to find out more or suggest a similar alternative", "Ignore the request and suggest something else entirely"], "correct_option_id": 2},
{"category": "wine", "question": "Which of these is a fortified wine?", "options": ["Prosecco", "Pinot Grigio", "Sherry", "Beaujolais Nouveau"], "correct_option_id": 2},
{"category": "wine", "question": "What is the purpose of 'swirling' wine in a glass before smelling it?", "options": ["To check for sediment", "To warm up the wine", "To release the aromatic compounds by increasing the surface area", "It is just for show"], "correct_option_id": 2},
{"category": "wine", "question": "A 'Magnum' bottle contains how much wine?", "options": ["750ml", "1 liter", "1.5 liters (2 bottles)", "3 liters (4 bottles)"], "correct_option_id": 2},
{"category": "wine", "question": "If a menu lists a wine as 'Pinot Noir, Burgundy, France,' how is it being identified?", "options": ["By grape, then region, then country", "By country, then grape, then region", "By region, then grape, then country", "By price, then grape, then region"], "correct_option_id": 0},
{"category": "wine", "question": "What is the primary flavor profile of Gewürztraminer?", "options": ["Green apple, lime, and wet stone", "Blackcurrant, cedar, and mint", "Lychee, rose petals, and ginger", "Strawberry, cherry, and raspberry"], "correct_option_id": 2},
{"category": "wine", "question": "What is the first step in the systematic approach to tasting wine?", "options": ["Taste", "Smell", "Look", "Think"], "correct_option_id": 2},
{"category": "wine", "question": "Which of these is a key region for high-quality Cabernet Sauvignon in the USA?", "options": ["Willamette Valley, Oregon", "Finger Lakes, New York", "Napa Valley, California", "Columbia Valley, Washington"], "correct_option_id": 2},
{"category": "wine", "question": "What is a 'corkage fee'?", "options": ["The price of a bottle of wine", "A fee charged to guests who bring their own bottle of wine to a restaurant", "The cost of replacing a faulty cork", "A tax on wine"], "correct_option_id": 1},
{"category": "wine", "question": "The term 'finish' when tasting wine refers to...", "options": ["The initial taste of the wine", "The wine's aroma", "The sensations and flavors that linger after you have swallowed or spit out the wine", "The color of the wine"], "correct_option_id": 2},
{"category": "wine", "question": "Which of the following is a sparkling wine from Italy?", "options": ["Champagne", "Cava", "Prosecco", "Sekt"], "correct_option_id": 2},
{"category": "wine", "question": "What does 'balance' in a wine mean?", "options": ["The wine has equal parts red and white grapes", "The components of the wine (acid, tannin, alcohol, fruit) are in harmony", "The bottle can stand up on its own", "The wine is not too expensive or too cheap"], "correct_option_id": 1},
{"category": "wine", "question": "Which tool is essential for serving wine properly in a restaurant?", "options": ["A bottle opener", "A wine key or 'waiter's friend'", "A can opener", "A large knife"], "correct_option_id": 1},
{"category": "wine", "question": "A classic pairing for oysters is...", "options": ["A full-bodied, oaky Chardonnay", "A big, tannic Cabernet Sauvignon", "A crisp, high-acid white wine like Muscadet or Chablis", "A sweet Port"], "correct_option_id": 2},
{"category": "wine", "question": "The winemaking process of leaving the juice in contact with the grape skins to extract color, tannin, and flavor is called...", "options": ["Pressing", "Fermentation", "Maceration", "Aging"], "correct_option_id": 2},
{"category": "wine", "question": "Which of the following is a well-known wine region in Germany?", "options": ["Tuscany", "Piedmont", "Mosel", "Douro"], "correct_option_id": 2},
{"category": "wine", "question": "When clearing glassware, what is the proper procedure?", "options": ["Grab as many glasses as you can by the rim", "Clear glasses even if guests are still drinking from them", "Clear empty glasses when appropriate, holding them by the stem", "Stack glasses inside each other to save trips"], "correct_option_id": 2},
{"category": "wine", "question": "What does 'Vieilles Vignes' mean on a French wine label?", "options": ["'Old Vines', suggesting the wine is made from grapes of older, often lower-yielding vines", "'New wine', for the current year's release", "'Grand Cru', the highest classification", "'Sweet wine'"], "correct_option_id": 0},
{"category": "wine", "question": "What is the primary difference between Sherry and Port production?", "options": ["Sherry is always sweet, Port is always dry", "Fortification for Sherry happens after fermentation is complete (making it dry), while for Port it happens during fermentation (making it sweet)", "Port is from Spain and Sherry is from Portugal", "There is no difference"], "correct_option_id": 1},
{"category": "wine", "question": "Which country is Cava a specialty of?", "options": ["Italy", "France", "Spain", "Germany"], "correct_option_id": 2},
{"category": "wine", "question": "If a table orders a second bottle of the same wine, what should you do?", "options": ["Refill their used glasses from the new bottle", "Bring a new set of clean glasses for the new bottle", "Pour the new wine into the old bottle", "Just leave the bottle on the table for them to pour"], "correct_option_id": 1},
{"category": "wine", "question": "A wine that is 'herbaceous' might have aromas of...", "options": ["Vanilla and coconut", "Bell pepper, grass, or mint", "Ripe peaches and apricots", "Chocolate and coffee"], "correct_option_id": 1},
{"category": "wine", "question": "What is the name of the winemaking process that converts sharp malic acid into softer lactic acid, often adding creamy or buttery notes?", "options": ["Alcoholic fermentation", "Carbonic maceration", "Malolactic fermentation", "Botrytis cinerea"], "correct_option_id": 2},
{"category": "wine", "question": "If a guest is overwhelmed by the wine list, what is a helpful selling technique?", "options": ["Point to the most expensive bottle", "Ask about their preferences (e.g., light vs. full-bodied) and offer two or three specific suggestions in different price ranges", "Tell them to just pick one at random", "Read the entire list out loud to them"], "correct_option_id": 1},
{"category": "wine", "question": "What is the main grape variety used in Chianti?", "options": ["Nebbiolo", "Sangiovese", "Barbera", "Montepulciano"], "correct_option_id": 1},

    # Cocktail questions (same as previous, included for completeness)
    {
        "category": "cocktail",
        "question": "What glass is a Pina Colada served in?",
        "options": ["Highball Glass", "Cognac Glass", "Martini Glass", "Whisky Glass"],
        "correct_option_id": 1
    },
    {
        "category": "cocktail",
        "question": "Which of the following is NOT an ingredient in a Long Island Iced Tea?",
        "options": ["Tito's Vodka", "Bombay Saphire", "Cointreau", "Amaretto"],
        "correct_option_id": 3
    },
    {
        "category": "cocktail",
        "question": "How is a Negroni prepared?",
        "options": ["Shaken", "Stirred", "Blended", "Muddled"],
        "correct_option_id": 1
    },
    {
        "category": "cocktail",
        "question": "What is the main spirit in a Caipirinha?",
        "options": ["Rum", "Cachaca", "Vodka", "Tequila"],
        "correct_option_id": 1
    },
    {
        "category": "cocktail",
        "question": "Which cocktail contains egg white?",
        "options": ["Margarita", "Whisky Sour", "Moscow Mule", "Pina Colada"],
        "correct_option_id": 1
    },
    {
        "category": "cocktail",
        "question": "What is the garnish for a Bloody Mary?",
        "options": ["Orange slice", "Celery stalk, cherry tomato, and pepper", "Pineapple and cherry", "Lime slice"],
        "correct_option_id": 1
    },
    {
        "category": "cocktail",
        "question": "Which of these cocktails is topped with soda?",
        "options": ["Aperol Spritz", "Sex on the Beach", "Cuba Libre", "Mai Tai"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the base spirit in a Moscow Mule?",
        "options": ["Gin", "Rum", "Vodka", "Tequila"],
        "correct_option_id": 2
    },
    {
        "category": "cocktail",
        "question": "Which ingredient is muddled in a Buenos Mojito?",
        "options": ["Brown sugar and lime wedges", "Orange and cherry", "Pineapple and mint", "Ginger and lime"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the preparation method for a Strawberry Daiquiri?",
        "options": ["Stirred", "Blended", "Dry Shake then Shake", "Muddled"],
        "correct_option_id": 2
    },
    {
        "category": "cocktail",
        "question": "Which cocktail is served in a copper mug?",
        "options": ["Moscow Mule", "Margarita", "Old Fashioned", "Pina Colada"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What type of juice is in a Cosmopolitan?",
        "options": ["Pineapple Juice", "Orange Juice", "Cranberry Juice", "Tomato Juice"],
        "correct_option_id": 2
    },
    {
        "category": "cocktail",
        "question": "Which two spirits are in a Mai Tai?",
        "options": ["Florde cana 12 Years and Florde cana 4 Years", "Tito's Vodka and Bombay Saphire", "Jose Cuervo and Patron Silver", "Jack Daniel's and Woodford Reserve"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the garnish for a Lychee Martini?",
        "options": ["3 Green Olives", "Lychee", "Lime slice", "Cherry"],
        "correct_option_id": 1
    },
    {
        "category": "cocktail",
        "question": "Which of the following is a non-alcoholic cocktail?",
        "options": ["Virgin Sangria", "Singapore Sling", "Rum and Ginger", "Cuba Libre"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the main flavor in a B-52?",
        "options": ["Coffee, Cream, and Orange", "Almond, Cherry, and Lime", "Coconut, Pineapple, and Rum", "Anise, Lemon, and Sugar"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "Which of these cocktails has a 'no more fresh strawberry' note?",
        "options": ["Strawberry Daiquiri", "Sangria", "Virgin Sangria", "Strawberry, Banana, Yoghurt and Honey"],
        "correct_option_id": 1
    },
    {
        "category": "cocktail",
        "question": "What sweetener is used in a Caipirinha?",
        "options": ["Sugar Syrup", "Honey", "Brown Sugar", "Agave Nectar"],
        "correct_option_id": 2
    },
    {
        "category": "cocktail",
        "question": "How many times is a Caipirinha shaken?",
        "options": ["Once", "Twice", "Three times (very fast)", "It is stirred, not shaken"],
        "correct_option_id": 2
    },
    {
        "category": "cocktail",
        "question": "What is the main spirit in an Old Fashioned?",
        "options": ["Woodford Reserve", "Bulleit Rye Whisky", "Jack Daniel's", "Jameson"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "Which of the following is NOT in a Pina Colada?",
        "options": ["Malibu", "Florde cana 4 Years", "Whipping Cream", "Amaretto"],
        "correct_option_id": 3
    },
    {
        "category": "cocktail",
        "question": "What is the preparation method for a Rum and Ginger?",
        "options": ["Shake", "Muddle and Shake", "Stir", "Build"],
        "correct_option_id": 1
    },
    {
        "category": "cocktail",
        "question": "Which glass is used for a Long Island Iced Tea?",
        "options": ["Highball Glass", "Mojito Glass", "Whisky Glass", "Cognac Glass"],
        "correct_option_id": 1
    },
    {
    "category": "cocktail",
    "question": "What are the ingredients of a Singapore Sling?",
    "options": ["Gin, Pineapple, Cherry Brandy, Lime, Grenadine", "Vodka, Orange, Cranberry, Peach Liqueur", "Rum, Lime, Coke", "Tequila, Cointreau, Lime, Sugar"],
    "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "Which of these cocktails is built directly in the glass?",
        "options": ["Cuba Libre", "Bloody Mary", "Mai Tai", "Singapore Sling"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the serving suggestion for a B-52?",
        "options": ["Serve with a straw and lighter", "Serve with a lime wedge", "Serve with a cherry", "Serve with an orange slice"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "Which ingredient is NOT in a Sex on the Beach?",
        "options": ["Tito's Vodka", "Peach Liqueur", "Orange Juice", "Pineapple Juice"],
        "correct_option_id": 3
    },
    {
        "category": "cocktail",
        "question": "What is the garnish for a Rum and Ginger?",
        "options": ["Slice of lime and slice ginger", "Slice of orange", "Pineapple and cherry", "Celery stalk"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "Which cocktail has the most ingredients?",
        "options": ["Long Island Iced Tea", "Mai Tai", "Pina Colada", "Singapore Sling"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the base spirit of a Cuba Libre?",
        "options": ["Florde cana 4 Years", "Florde cana 12 Years", "Captain Morgan", "Malibu"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "Which of these cocktails contains tomato juice?",
        "options": ["Bloody Mary", "Sex on the Beach", "Sangria", "Cosmopolitan"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the garnish for a Mai Tai?",
        "options": ["Pineapple and cherry", "Orange and cherry", "Lime and mint", "Celery and tomato"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "Which cocktail is made with cachaca?",
        "options": ["Caipirinha", "Mojito", "Daiquiri", "Margarita"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the main flavor of a Negroni?",
        "options": ["Sweet and Sour", "Bitter and Sweet", "Spicy and Sweet", "Fruity and Sweet"],
        "correct_option_id": 1
    },
    {
        "category": "cocktail",
        "question": "Which glass is used for an Aperol Spritz?",
        "options": ["Red Wine Glass", "Highball Glass", "Whisky Glass", "Martini Glass"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "Which ingredient gives a Whisky Sour its foam?",
        "options": ["Egg White", "Sugar Syrup", "Angostura Bitters", "Lime Juice"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the sweetener in an Old Fashioned?",
        "options": ["White Sugar Cubes", "Brown Sugar", "Sugar Syrup", "Honey"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "Which cocktail is made with Bulleit Rye Whisky?",
        "options": ["Manhattan", "Old Fashioned", "Whisky Sour", "Rum and Ginger"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the preparation for a Sangria?",
        "options": ["Stir", "Shake", "Muddle", "Blend"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "Which glass is used for a Moscow Mule?",
        "options": ["Copper Mug", "Highball Glass", "Whisky Glass", "Red Wine Glass"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the base spirit of a Buenos Mojito?",
        "options": ["Florde cana 12 Years", "Florde cana 4 Years", "Captain Morgan", "Malibu"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "Which cocktail contains passion fruit?",
        "options": ["Passion Fruit Mojito", "Pina Colada", "Sex on the Beach", "Singapore Sling"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the difference between a Dry Martini and a Dirty Martini?",
        "options": ["A Dirty Martini has olive juice", "A Dry Martini has more vermouth", "A Dirty Martini is shaken, not stirred", "A Dry Martini has a lemon twist instead of an olive"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the garnish for a Cosmopolitan?",
        "options": ["Cherry and lime slice", "Orange twist", "3 Green Olives", "Lychee"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "Which cocktail contains basil leaves?",
        "options": ["Pineapple Basil Martini", "Basil Bramble", "Both A and B", "None of the above"],
        "correct_option_id": 2
    },
    {
        "category": "cocktail",
        "question": "What is the coffee liqueur in an Espresso Martini?",
        "options": ["Kahlua", "Baileys", "Cointreau", "Amaretto"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "Which cocktail is a non-alcoholic version of a Pina Colada?",
        "options": ["Virgin Pina Colada", "Mango Mint Cooler", "Single Mojito", "Virgin Sangria"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the main ingredient in a Mango Mint Cooler?",
        "options": ["Fresh Mango", "Mango Syrup", "Mint Leaves", "All of the above"],
        "correct_option_id": 3
    },
    {
        "category": "cocktail",
        "question": "Which cocktail is a non-alcoholic version of a Bloody Mary?",
        "options": ["Virgin Bloody Mary", "Single Mojito", "Virgin Sangria", "Virgin Pina Colada"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "Which cocktail contains yoghurt?",
        "options": ["Strawberry, Banana, Yoghurt and Honey", "Passion Fruit, Mango, Orange, Yoghurt and Honey", "Mango, Orange, Mint, Yoghurt and Honey", "All of the above"],
        "correct_option_id": 3
    },
    {
        "category": "cocktail",
        "question": "How is an Irish Coffee served?",
        "options": ["In a latte glass with a cream float", "In a coffee mug with whipped cream", "In a sherry glass with a sugar rim", "In a highball glass with ice"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "Which cocktail is served as a layered shot?",
        "options": ["B-52", "El Caramel", "Lemonade", "Mezcal Margarita"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the main spirit in a Mezcal Margarita?",
        "options": ["Mezcal", "Tequila", "Vodka", "Rum"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "Which cocktail is described as a 'Classic cocktail Porn-Star Martini using El Caramel instead of Vanilla Vodka'?",
        "options": ["El Porno", "El Caramel", "Passion Fruit Martini", "Dirty Martini"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the base spirit of a Strawberry Daiquiri?",
        "options": ["Flor De Cana 4 Year", "Florde cana 12 Years", "Captain Morgan", "Malibu"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "Which cocktail is described as 'Refreshing & not too strong cocktail with basil, Gin'?",
        "options": ["Basil Bramble", "Pineapple Basil Martini", "Singapore Sling", "Tom Collins"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the standard pour for a shot of Tito's Vodka?",
        "options": ["30ml", "40ml", "50ml", "60ml"],
        "correct_option_id": 2
    },
    {
        "category": "cocktail",
        "question": "Which glass is used for a neat pour of Grappa?",
        "options": ["Cherry Glass", "Whisky Glass", "Cognac Glass", "Shot Glass"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "Which of these is an aperitif?",
        "options": ["Campari", "Limoncello", "Amaretto", "Port Wine"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "Which of these is a digestif?",
        "options": ["Jagermeister", "Martini Bianco", "Ricard", "Campari"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "Which of these is a liquor?",
        "options": ["Baileys", "Belvedere", "Bombay Sapphire", "Bulleit Rye"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the standard glass for a gin and tonic?",
        "options": ["Highball Glass", "Mojito Glass", "Siderite Glass", "Whisky Glass"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "Which tequila is aged the longest?",
        "options": ["Milagro Anejo", "Patron Silver", "Jose Cuervo", "Don Julio 1942"],
        "correct_option_id": 3
    },
    {
        "category": "cocktail",
        "question": "Which of these is a blended Scotch whisky?",
        "options": ["J.W. Black Label", "Macallan 12 Year", "Glenfiddich 15 Year", "Hibiki Harmony"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the suggested garnish for a Hendricks gin and tonic?",
        "options": ["Cucumber and lime", "Lime and mint", "Orange and cherry", "Lemon and olive"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "Which of these rums is a 12-year-old expression?",
        "options": ["Florde cana 12 Year", "Florde cana 4 Year", "Captain Morgan", "Malibu"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "Which of these is a premium vodka?",
        "options": ["Grey Goose", "Tito's", "Belvedere", "All of the above"],
        "correct_option_id": 3
    },
    {
        "category": "cocktail",
        "question": "What is the difference between an aperitif and a digestif?",
        "options": ["Aperitifs are served before a meal, digestifs are served after", "Aperitifs are sweet, digestifs are bitter", "Aperitifs are Italian, digestifs are French", "There is no difference"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What does 'on the rocks' mean?",
        "options": ["Served with ice", "Served neat", "Served in a chilled glass", "Served with a mixer"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the purpose of a double strain?",
        "options": ["To remove small ice chips and fruit pulp", "To make the drink colder", "To mix the ingredients more thoroughly", "To add more air to the drink"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the main flavor of Campari?",
        "options": ["Bitter orange", "Sweet cherry", "Sour lemon", "Spicy ginger"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the difference between tequila and mezcal?",
        "options": ["Mezcal can be made from any type of agave, while tequila can only be made from blue agave", "Mezcal has a smoky flavor", "Both A and B", "None of the above"],
        "correct_option_id": 2
    },
    {
        "category": "cocktail",
        "question": "What is the main flavor of Cointreau?",
        "options": ["Orange", "Lemon", "Lime", "Grapefruit"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the main flavor of Amaretto?",
        "options": ["Almond", "Cherry", "Anise", "Hazelnut"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the main flavor of Kahlua?",
        "options": ["Coffee", "Chocolate", "Caramel", "Vanilla"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the main flavor of Baileys?",
        "options": ["Irish cream and whiskey", "Coffee and cream", "Chocolate and cream", "Caramel and cream"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the main flavor of Grand Marnier?",
        "options": ["Cognac and orange", "Rum and lime", "Whiskey and cherry", "Vodka and cranberry"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the main flavor of Chambord?",
        "options": ["Raspberry", "Blackberry", "Blueberry", "Strawberry"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the main flavor of St. Germain?",
        "options": ["Elderflower", "Rose", "Lavender", "Hibiscus"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the main flavor of Aperol?",
        "options": ["Bitter orange and rhubarb", "Sweet cherry and almond", "Sour lemon and lime", "Spicy ginger and cinnamon"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the main flavor of Fernet-Branca?",
        "options": ["Bitter herbs and spices", "Sweet fruits and flowers", "Sour citrus and berries", "Spicy peppers and roots"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the main flavor of Jagermeister?",
        "options": ["Licorice and herbs", "Cinnamon and spices", "Citrus and fruits", "Mint and menthol"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the main flavor of Sambuca?",
        "options": ["Anise", "Licorice", "Fennel", "All of the above"],
        "correct_option_id": 3
    },
    {
        "category": "cocktail",
        "question": "What is the main flavor of Limoncello?",
        "options": ["Lemon", "Lime", "Orange", "Grapefruit"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the main flavor of Chartreuse?",
        "options": ["Herbs and spices", "Fruits and flowers", "Citrus and berries", "Peppers and roots"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the main flavor of Benedictine?",
        "options": ["Herbs and spices", "Fruits and flowers", "Citrus and berries", "Peppers and roots"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the main flavor of Drambuie?",
        "options": ["Scotch whisky, honey, herbs, and spices", "Irish whiskey, coffee, and cream", "Bourbon whiskey, cherry, and orange", "Rye whiskey, vermouth, and bitters"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the main flavor of Southern Comfort?",
        "options": ["Whiskey, fruits, and spices", "Rum, coconut, and pineapple", "Vodka, cranberry, and orange", "Gin, lime, and cherry"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the main flavor of Pimm's No. 1?",
        "options": ["Gin, fruits, and spices", "Vodka, citrus, and herbs", "Rum, berries, and flowers", "Whiskey, peppers, and roots"],
        "correct_option_id": 0
    },
    {
        "category": "cocktail",
        "question": "What is the main flavor of Absinthe?",
        "options": ["Anise and wormwood", "Licorice and fennel", "Mint and menthol", "Cinnamon and cloves"],
        "correct_option_id": 0
    }
]

SCENARIOS = [
    {
        "id": str(uuid4()),
        "description": "A customer complains that their steak is overcooked. How do you handle it?",
        "options": [
            "Apologize and offer a replacement dish",
            "Tell them it's cooked as requested",
            "Ignore the complaint and walk away",
            "Offer a discount but no replacement",
        ],
        "correct_option_id": 0,
        "feedback": "Apologizing and offering a replacement shows professionalism and prioritizes customer satisfaction."
    },
    {
        "id": str(uuid4()),
        "description": "A customer has a food allergy and asks about ingredients. What do you do?",
        "options": [
            "Check with the chef and provide accurate information",
            "Guess the ingredients to save time",
            "Tell them all dishes are allergen-free",
            "Suggest they avoid ordering",
        ],
        "correct_option_id": 0,
        "feedback": "Always verify with the chef to ensure safety and build trust."
    },
    {
        "id": str(uuid4()),
        "description": "A large party arrives without a reservation. The restaurant is nearly full. What do you do?",
        "options": [
            "Politely explain the situation and offer to accommodate as soon as possible",
            "Turn them away immediately",
            "Seat them by removing other guests",
            "Ignore them and hope they leave",
        ],
        "correct_option_id": 0,
        "feedback": "Polite communication and finding a solution maintain good customer relations."
    },
    {
        "id": str(uuid4()),
        "description": "A customer spills wine on their clothes. How do you respond?",
        "options": [
            "Offer club soda, napkins, and a sincere apology",
            "Laugh and say it happens all the time",
            "Ignore the incident",
            "Charge them for the spilled wine",
        ],
        "correct_option_id": 0,
        "feedback": "Offering assistance shows care and can turn a negative experience positive."
    },
    {
        "id": str(uuid4()),
        "description": "A customer is unhappy with the wait time for their food. What do you do?",
        "options": [
            "Apologize, explain the delay, and offer a complimentary item",
            "Tell them the kitchen is busy",
            "Ask them to leave if they're unhappy",
            "Ignore their complaint",
        ],
        "correct_option_id": 0,
        "feedback": "Acknowledging the issue and offering compensation improves customer experience."
    },
    {
        "id": str(uuid4()),
        "description": "A customer requests a dish not on the menu. How do you handle it?",
        "options": [
            "Check with the kitchen if it can be accommodated",
            "Say it's not possible without checking",
            "Promise it can be done without verifying",
            "Suggest they order something else rudely",
        ],
        "correct_option_id": 0,
        "feedback": "Checking with the kitchen shows willingness to accommodate special requests."
    },
    {
        "id": str(uuid4()),
        "description": "A customer is being disruptive and loud. What do you do?",
        "options": [
            "Politely ask them to lower their volume for other guests' comfort",
            "Ignore them and hope they quiet down",
            "Confront them aggressively",
            "Ask another table to handle it",
        ],
        "correct_option_id": 0,
        "feedback": "Polite intervention maintains a pleasant atmosphere for all guests."
    },
    {
        "id": str(uuid4()),
        "description": "A customer leaves a negative review online about their experience. What do you do?",
        "options": [
            "Respond professionally, apologize, and offer to address their concerns",
            "Ignore the review",
            "Reply defensively and argue",
            "Delete the review if possible",
        ],
        "correct_option_id": 0,
        "feedback": "A professional response can mitigate damage and show commitment to improvement."
    },
    {
        "id": str(uuid4()),
        "description": "A customer asks for a wine pairing suggestion. What do you do?",
        "options": [
            "Suggest a wine based on their dish and preferences",
            "Recommend the most expensive wine",
            "Say you don’t know and walk away",
            "Suggest a random wine without details",
        ],
        "correct_option_id": 0,
        "feedback": "Tailored suggestions enhance the dining experience and show expertise."
    },
    {
        "id": str(uuid4()),
        "description": "A customer’s credit card is declined. How do you handle it discreetly?",
        "options": [
            "Quietly inform them and ask for another payment method",
            "Announce it loudly to the table",
            "Refuse service and ask them to leave",
            "Ignore it and hope they pay later",
        ],
        "correct_option_id": 0,
        "feedback": "Discreet handling maintains the customer’s dignity and professionalism."
    },
]

def validate_quiz_data():
    for quiz in QUIZ_DATA:
        if len(quiz["question"]) > 300:
            logger.warning(f"Question too long: {quiz['question'][:50]}... ({len(quiz['question'])} chars)")
        for option in quiz["options"]:
            if len(option) > 100:
                logger.warning(f"Option too long in question '{quiz['question'][:50]}...': {option[:50]}... ({len(option)} chars)")
        if quiz["correct_option_id"] >= len(quiz["options"]):
            logger.error(f"Invalid correct_option_id in question: {quiz['question']}")

# Retry decorators for API calls
@retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type(httpx.ConnectError)
)
async def send_poll_with_retry(bot, chat_id, question, options, correct_option_id):
    return await bot.send_poll(
        chat_id=chat_id,
        question=question,
        options=options,
        type="quiz",
        correct_option_id=correct_option_id,
        is_anonymous=False
    )

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type(httpx.ConnectError)
)
async def send_message_with_retry(bot, chat_id, text):
    return await bot.send_message(chat_id=chat_id, text=text)

async def send_pronunciation(bot, chat_id, text, lang='en'):
    """Generate TTS audio and send as voice message."""
    try:
        # Generate TTS
        tts = gTTS(text=text, lang=lang, slow=True)  # Slow for clearer pronunciation learning
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp3') as tmp_mp3:
            tts.save(tmp_mp3.name)
        
        # Convert to OGG (Telegram voice requires OGG)
        audio = AudioSegment.from_mp3(tmp_mp3.name)
        ogg_path = tmp_mp3.name.replace('.mp3', '.ogg')
        audio.export(ogg_path, format='ogg', codec='libopus')
        
        # Send voice
        with open(ogg_path, 'rb') as voice_file:
            await bot.send_voice(chat_id=chat_id, voice=voice_file)
        
        # Clean up
        os.remove(tmp_mp3.name)
        os.remove(ogg_path)
    except Exception as e:
        logger.error(f"Failed to generate/send pronunciation: {e}")
        await bot.send_message(chat_id=chat_id, text="Sorry, couldn't generate audio. Here's the IPA for manual practice.")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send welcome message with bot features."""
    await update.message.reply_text(
        "Welcome to the El Gaucho Academy! 🍴🍷🍹\n"
        "I can help you learn about our menu, cocktails, and wines, test your knowledge with quizzes, or train with scenarios.\n\n"
        "Commands:\n"
        "/topics - List all menu items, cocktails, and wines\n"
        "/setrole - Choose your job role (e.g., Waiter, Bartender)\n"
        "/quiz - Start a quiz (Food, Wine, Cocktail, or Mixed)\n"
        "/endquiz - End the quiz and see your score\n"
        "/scenario - Practice a customer service scenario\n"
        "/flashcard - Study a random menu or cocktail term\n"
        "/leaderboard - View top quiz scores\n\n"
        "Type a menu item, cocktail, or wine (e.g., 'provoleta' or 'mojito') to get details!"
    )
    # Add user to subscribers for daily messages
    if not context.bot_data.get("user_ids"):
        context.bot_data["user_ids"] = set()
    context.bot_data["user_ids"].add(update.effective_user.id)

async def topics(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """List all menu items, cocktails, and wines in paginated messages."""
    if not ALL_DATA:
        await update.message.reply_text("No menu items, cocktails, or wines available.")
        return
    items = sorted(ALL_DATA.keys())
    message = "Available topics:\n"
    for item in items:
        if len(message) + len(item) + 1 > 4000:  # Avoid exceeding Telegram's message limit
            await update.message.reply_text(message)
            message = "Available topics (continued):\n"
        message += f"- {item}\n"
    await update.message.reply_text(message)

async def set_role(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Prompt user to select a job role."""
    keyboard = [
        [InlineKeyboardButton("Waiter/Waitress", callback_data="role_waiter")],
        [InlineKeyboardButton("Kitchen", callback_data="role_kitchen")],
        [InlineKeyboardButton("Bartender", callback_data="role_bartender")],
        [InlineKeyboardButton("Food Runner", callback_data="role_runner")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("Select your role:", reply_markup=reply_markup)

async def handle_role(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle role selection and store it."""
    query = update.callback_query
    await query.answer()
    role = query.data.replace("role_", "").capitalize()
    context.user_data["role"] = role
    await query.edit_message_text(f"Role set to {role}!")

async def quiz(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Prompt user to select quiz type."""
    if not QUIZ_DATA:
        await update.message.reply_text("No quiz questions available.")
        return
    keyboard = [
        [InlineKeyboardButton("Food", callback_data="quiz_food")],
        [InlineKeyboardButton("Wine", callback_data="quiz_wine")],
        [InlineKeyboardButton("Cocktail", callback_data="quiz_cocktail")],
        [InlineKeyboardButton("Mixed", callback_data="quiz_mixed")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("Select quiz type:", reply_markup=reply_markup)

async def start_quiz(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Start the quiz based on selected type."""
    query = update.callback_query
    await query.answer()
    quiz_type = query.data.replace("quiz_", "")
    context.user_data["quiz_type"] = quiz_type
    context.user_data["quiz_score"] = 0
    context.user_data["quiz_total"] = 0
    context.user_data["in_quiz"] = True
    context.user_data["answered_questions"] = []  # Track answered questions
    context.user_data["quiz_chat_id"] = update.effective_chat.id  # Store chat ID
    await query.edit_message_text(
        f"Starting {quiz_type.capitalize()} quiz! Answer the polls to test your knowledge. "
        "Use /endquiz to stop and see your score."
    )
    await send_quiz_question(update, context)

async def send_quiz_question(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send a random quiz question based on quiz type."""
    if not context.user_data.get("in_quiz"):
        return
    
    quiz_type = context.user_data.get("quiz_type", "mixed")
    chat_id = context.user_data.get("quiz_chat_id")
    available_questions = [
        q for q in QUIZ_DATA 
        if (quiz_type == "mixed" or q["category"] == quiz_type) 
        and q["question"] not in context.user_data.get("answered_questions", [])
    ]
    
    if not available_questions:
        score = context.user_data.get("quiz_score", 0)
        total = context.user_data.get("quiz_total", 0)
        user_name = update.effective_user.first_name
        try:
            await context.bot.send_message(
                chat_id=chat_id,
                text=(
                    f"No more {quiz_type} questions available. Quiz ended! "
                    f"{user_name}, your score: {score}/{total}"
                )
            )
            # Update leaderboard
            if not context.bot_data.get("leaderboard"):
                context.bot_data["leaderboard"] = []
            context.bot_data["leaderboard"].append({
                "user_id": update.effective_user.id,
                "name": user_name,
                "score": score,
                "total": total,
                "quiz_type": quiz_type
            })
        except Exception as e:
            logger.error(f"Failed to send quiz end message to chat {chat_id}: {e}")
            await context.bot.send_message(
                chat_id=chat_id,
                text="Unable to send quiz results due to an error. Your score was recorded."
            )
        finally:
            context.user_data["in_quiz"] = False
            context.user_data.pop("quiz_score", None)
            context.user_data.pop("quiz_total", None)
            context.user_data.pop("current_question", None)
            context.user_data.pop("current_poll_id", None)
            context.user_data.pop("quiz_type", None)
            context.user_data.pop("answered_questions", None)
            context.user_data.pop("quiz_chat_id", None)
        return
    
    question = random.choice(available_questions)
    context.user_data["current_question"] = question
    context.user_data["answered_questions"].append(question["question"])
    
    # Truncate poll options to exactly 100 characters max, with "..." if needed
    truncated_options = [
        opt if len(opt) <= 100 else opt[:97] + "..."
        for opt in question["options"]
    ]
    
    try:
        poll = await send_poll_with_retry(
            bot=context.bot,
            chat_id=chat_id,
            question=question["question"][:300],  # Ensure question is also within limits
            options=truncated_options,
            correct_option_id=question["correct_option_id"]
        )
        context.user_data["current_poll_id"] = poll.poll.id
        await send_message_with_retry(
            bot=context.bot,
            chat_id=chat_id,
            text=f"Current score: {context.user_data['quiz_score']}/{context.user_data['quiz_total']}. "
                 "Use /endquiz to stop."
        )
        await asyncio.sleep(1)  # Avoid rate limits
    except Exception as e:
        logger.error(f"Failed to send quiz question to chat {chat_id}: {e}")
        await send_message_with_retry(
            bot=context.bot,
            chat_id=chat_id,
            text="Error sending question. Please try again or use /endquiz to stop."
        )

async def handle_quiz_answer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle quiz poll answers and update score."""
    if not context.user_data.get("in_quiz"):
        return
    poll_answer = update.poll_answer
    if poll_answer.poll_id != context.user_data.get("current_poll_id"):
        return
    
    chat_id = context.user_data.get("quiz_chat_id")
    user_id = poll_answer.user.id
    correct_option_id = context.user_data["current_question"]["correct_option_id"]
    context.user_data["quiz_total"] += 1
    
    if poll_answer.option_ids and poll_answer.option_ids[0] == correct_option_id:
        context.user_data["quiz_score"] += 1
        feedback = "Correct! 🎉"
    else:
        correct_answer = context.user_data["current_question"]["options"][correct_option_id]
        feedback = f"Incorrect. The correct answer was: {correct_answer}."
    
    try:
        await send_message_with_retry(
            bot=context.bot,
            chat_id=chat_id,
            text=feedback
        )
        await send_quiz_question(update, context)
    except httpx.ConnectError as e:
        logger.error(f"Connectivity error handling quiz answer for chat {chat_id}: {e}")
        await send_message_with_retry(
            bot=context.bot,
            chat_id=chat_id,
            text="Network issue detected. Please wait a moment or use /endquiz to stop."
        )
    except Exception as e:
        logger.error(f"Unexpected error handling quiz answer for chat {chat_id}: {e}")
        await send_message_with_retry(
            bot=context.bot,
            chat_id=chat_id,
            text="Error processing answer. Please try again or use /endquiz to stop."
        )

async def end_quiz(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """End the quiz and display the score."""
    if not context.user_data.get("in_quiz"):
        await update.message.reply_text("You are not in a quiz. Start one with /quiz!")
        return
    score = context.user_data.get("quiz_score", 0)
    total = context.user_data.get("quiz_total", 0)
    user_name = update.effective_user.first_name
    quiz_type = context.user_data.get("quiz_type", "mixed")
    chat_id = context.user_data.get("quiz_chat_id")
    try:
        await context.bot.send_message(
            chat_id=chat_id,
            text=f"Quiz ({quiz_type.capitalize()}) ended! {user_name}, your score: {score}/{total}"
        )
        # Update leaderboard
        if not context.bot_data.get("leaderboard"):
            context.bot_data["leaderboard"] = []
        context.bot_data["leaderboard"].append({
            "user_id": update.effective_user.id,
            "name": user_name,
            "score": score,
            "total": total,
            "quiz_type": quiz_type
        })
    except Exception as e:
        logger.error(f"Failed to send quiz end message to chat {chat_id}: {e}")
        await update.message.reply_text("Error ending quiz. Your score was recorded.")
    finally:
        context.user_data["in_quiz"] = False
        context.user_data.pop("quiz_score", None)
        context.user_data.pop("quiz_total", None)
        context.user_data.pop("current_question", None)
        context.user_data.pop("current_poll_id", None)
        context.user_data.pop("quiz_type", None)
        context.user_data.pop("answered_questions", None)
        context.user_data.pop("quiz_chat_id", None)

async def scenario(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send a random customer service scenario."""
    if not SCENARIOS:
        await update.message.reply_text("No scenarios available.")
        return
    scenario = random.choice(SCENARIOS)
    
    # Validate scenario data
    if not scenario.get("description") or not scenario.get("options") or len(scenario["options"]) <= scenario["correct_option_id"]:
        logger.error(f"Invalid scenario data: {scenario}")
        await update.message.reply_text("Error loading scenario. Please try again with /scenario.")
        return

    # Ensure callback_data is within limits (truncate options if necessary)
    keyboard = []
    for i, opt in enumerate(scenario["options"]):
        # Truncate option text to ensure callback_data stays under 64 bytes
        truncated_opt = opt[:50] + "..." if len(opt) > 50 else opt
        callback_data = f"scenario_{i}_{scenario['correct_option_id']}"
        if len(callback_data.encode('utf-8')) > 64:
            logger.warning(f"Callback data too long for option {i}: {callback_data}")
            truncated_opt = truncated_opt[:30] + "..."
        keyboard.append([InlineKeyboardButton(text=truncated_opt, callback_data=callback_data)])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    # Check message length and split if necessary
    message = f"Scenario: {scenario['description']}\n\nChoose the best response:"
    if len(message) > 4000:
        message = f"Scenario: {scenario['description'][:3500]}...\n\nChoose the best response:"
    
    try:
        await update.message.reply_text(message, reply_markup=reply_markup)
        context.user_data["current_scenario"] = scenario
    except Exception as e:
        logger.error(f"Failed to send scenario: {e}")
        await update.message.reply_text("Error displaying scenario. Please try again with /scenario.")

async def handle_scenario_answer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle scenario answer and provide feedback."""
    query = update.callback_query
    await query.answer()
    
    if not context.user_data.get("current_scenario"):
        await query.edit_message_text("No active scenario. Start a new one with /scenario.")
        return
    
    try:
        _, selected_option, correct_option = query.data.split("_")
        selected_option = int(selected_option)
        correct_option = int(correct_option)
        scenario = context.user_data["current_scenario"]
        
        feedback = scenario["feedback"] if selected_option == correct_option else (
            f"Incorrect. The correct option was: {scenario['options'][correct_option]}.\n\n"
            f"Feedback: {scenario['feedback']}"
        )
        await query.edit_message_text(
            f"Your choice: {scenario['options'][selected_option]}\n\n{feedback}",
            reply_markup=None
        )
    except Exception as e:
        logger.error(f"Error handling scenario answer: {e}")
        await query.edit_message_text("Error processing your answer. Try another scenario with /scenario.")
    
    context.user_data.pop("current_scenario", None)

async def flashcard(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send a random flashcard for a menu item, wine, or cocktail."""
    if not ALL_DATA:
        await update.message.reply_text("No flashcards available.")
        return
    term = random.choice(list(ALL_DATA.keys()))
    keyboard = [[InlineKeyboardButton("Show Answer", callback_data=f"flashcard_{term}")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(f"Flashcard: {term}", reply_markup=reply_markup)

async def handle_flashcard_answer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show flashcard answer."""
    query = update.callback_query
    await query.answer()
    term = query.data.replace("flashcard_", "")
    answer = ALL_DATA.get(term, "No details available.")
    if isinstance(answer, dict):
        answer_text = f"**{term}**\nDescription: {answer.get('description', '')}"
        if 'ingredients' in answer:
            answer_text += f"\nIngredients: {', '.join(answer['ingredients'])}\nPreparation: {answer['preparation']}\nGlass: {answer['glass']}\nGarnish: {answer['garnish']}"
        if answer.get("description"):
            answer_text += f"\nDescription: {answer['description']}"
    else:
        answer_text = answer
    await query.edit_message_text(f"Flashcard: {term}\n\n{answer_text}", parse_mode="Markdown")

async def leaderboard(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Display top 10 quiz scores."""
    if not context.bot_data.get("leaderboard"):
        await update.message.reply_text("No leaderboard data yet.")
        return
    sorted_scores = sorted(
        context.bot_data["leaderboard"],
        key=lambda x: x["score"] / max(x["total"], 1),
        reverse=True
    )[:10]
    message = "Leaderboard (Top 10):\n"
    for i, entry in enumerate(sorted_scores, 1):
        message += f"{i}. {entry['name']} - {entry['score']}/{entry['total']} ({entry['quiz_type'].capitalize()})\n"
    await update.message.reply_text(message)

async def dish_of_the_day(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send daily message with a random menu item, wine, or cocktail."""
    if not ALL_DATA:
        return
    item = random.choice(list(ALL_DATA.keys()))
    message = f"Dish/Wine/Cocktail of the Day: {item}\n\n"
    data = ALL_DATA[item]
    if isinstance(data, dict):
        message += f"Description: {data.get('description', '')}"
        if 'ingredients' in data:
            message += f"\nIngredients: {', '.join(data['ingredients'])}"
        if 'preparation' in data:
            message += f"\nPreparation: {data['preparation']}"
        if 'glass' in data:
            message += f"\nGlass: {data['glass']}"
        if 'garnish' in data:
            message += f"\nGarnish: {data['garnish']}"
    else:
        message += data
    for user_id in context.bot_data.get("user_ids", set()):
        try:
            await context.bot.send_message(chat_id=user_id, text=message, parse_mode="Markdown")
        except Exception as e:
            logger.error(f"Failed to send daily message to user {user_id}: {e}")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle text messages for menu, wine, or cocktail lookup."""
    if not ALL_DATA:
        await update.message.reply_text("No menu items, cocktails, or wines available.")
        return

    query = update.message.text.lower().strip()

    # First, check for an exact match in aliases and data keys
    exact_match = None
    if query in ALL_ALIASES:
        exact_match = ALL_ALIASES[query]
    elif query in ALL_DATA:
        exact_match = query

    if exact_match:
        best_match = exact_match
    else:
        # If no exact match, use fuzzy search
        best_match = None
        best_score = 0
        for alias, item in ALL_ALIASES.items():
            score = fuzz.ratio(query, alias.lower())
            if score > best_score and score >= 60:
                best_score = score
                best_match = item

    if best_match:
        data = ALL_DATA.get(best_match, "No details available.")
        response = f"**{best_match.title()}**\n"
        
        if isinstance(data, dict):
            response += f"{data.get('description', '')}\n\n"
            if 'ipa' in data:
                response += f"IPA Pronunciation: {data['ipa']}\n"
            if 'pronunciation_lang' in data:
                # Add inline button for audio
                keyboard = [[InlineKeyboardButton("🔊 Hear Pronunciation", callback_data=f"pronounce_{best_match}")]]
                reply_markup = InlineKeyboardMarkup(keyboard)
                await update.message.reply_text(response, parse_mode="Markdown", reply_markup=reply_markup)
                return
            # For cocktails or others
            if 'ingredients' in data:
                response += f"Ingredients: {', '.join(data['ingredients'])}\n"
            if 'preparation' in data:
                response += f"Preparation: {data['preparation']}\n"
            if 'glass' in data:
                response += f"Glass: {data['glass']}\n"
            if 'garnish' in data:
                response += f"Garnish: {data['garnish']}"
            if data.get("description"):
                response += f"\nDescription: {data['description']}"
        else:
            response += data
        
        await update.message.reply_text(response, parse_mode="Markdown")
    else:
        await update.message.reply_text("No match found. Try rephrasing or use /topics to see available items.")

async def handle_pronounce(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle 'Pronounce' button press."""
    query = update.callback_query
    await query.answer()
    wine_key = query.data.replace("pronounce_", "")
    data = ALL_DATA.get(wine_key)
    if data and 'pronunciation_lang' in data:
        await send_pronunciation(
            bot=context.bot,
            chat_id=query.message.chat_id,
            text=wine_key.title(),  # Pronounce the wine name
            lang=data['pronunciation_lang']
        )
    else:
        await query.edit_message_text("Pronunciation not available for this item.")

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Log errors."""
    logger.error(f"Update {update} caused error {context.error}")

def main() -> None:
    """Run the bot."""
    persistence = PicklePersistence(filepath="fnb_bot_data")
    application = Application.builder().token("7637360991:AAEm_k5u14QkfGdJOfLQIf_6FMBX_rzMyI0").persistence(persistence).build()
    
    # Verify job queue is available
    if application.job_queue is None:
        logger.error("Job queue is not initialized. Ensure python-telegram-bot v20.x is installed and configured correctly.")
        raise RuntimeError("Job queue is not initialized.")
    
    # Schedule daily message
    application.job_queue.run_daily(
        callback=dish_of_the_day,
        time=time(hour=9, minute=0),
        days=(0, 1, 2, 3, 4, 5, 6)  # Run every day
    )
    
    # Add handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("topics", topics))
    application.add_handler(CommandHandler("setrole", set_role))
    application.add_handler(CommandHandler("quiz", quiz))
    application.add_handler(CommandHandler("endquiz", end_quiz))
    application.add_handler(CommandHandler("scenario", scenario))
    application.add_handler(CommandHandler("flashcard", flashcard))
    application.add_handler(CommandHandler("leaderboard", leaderboard))
    application.add_handler(CallbackQueryHandler(handle_role, pattern="^role_"))
    application.add_handler(CallbackQueryHandler(start_quiz, pattern="^quiz_"))
    application.add_handler(CallbackQueryHandler(handle_scenario_answer, pattern="^scenario_"))
    application.add_handler(CallbackQueryHandler(handle_flashcard_answer, pattern="^flashcard_"))
    application.add_handler(CallbackQueryHandler(handle_pronounce, pattern="^pronounce_"))
    application.add_handler(PollAnswerHandler(handle_quiz_answer))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.add_error_handler(error_handler)
    
    # Start the bot
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()