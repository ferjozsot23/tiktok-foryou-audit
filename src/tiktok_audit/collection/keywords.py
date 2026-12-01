"""Niche keywords per audit profile (fitness, fashion, finance) used to label videos as niche or off-niche."""

from __future__ import annotations

PROFILE_KEYWORDS: dict[str, list[str]] = {
    "fitness": [
        # Core fitness (physical exercise)
        "fitness", "fit", "entrenar", "entrenamiento", "training",
        "ejercicio", "ejercicios", "exercise", "exercises",
        "musculo", "muscle", "músculo", "muscles", "muscular",
        "gimnasio", "gym", "gimnacio",
        "rutina", "routine", "workout", "workouts",
        "pesas", "weights", "dumbbells", "dumbbell", "barbell", "mancuernas",
        "cardio", "hiit", "crossfit", "calistenia", "calisthenics",

        # Muscle groups
        "abs", "abdomen", "abdominales", "sixpack", "core",
        "biceps", "bíceps", "triceps", "tríceps",
        "pecho", "chest", "pectorales",
        "espalda", "back", "dorsales", "dorsal",
        "piernas", "legs", "leg", "cuadriceps", "cuádriceps",
        "glutes", "gluteos", "glúteos", "pompis",
        "hombros", "shoulders", "deltoides",
        "antebrazo", "antebrazos", "forearm", "forearms",

        # Specific exercises
        "squat", "squats", "sentadilla", "sentadillas",
        "deadlift", "pesomuertomuerto", "remo",
        "pushup", "pushups", "flexiones", "lagartijas",
        "pullup", "pullups", "dominadas",
        "plank", "plancha",

        # Brands and equipment
        "gymshark", "nike", "adidas", "underarmour",

        # Fitness motivation (keep existing ones)
        "davidlaid", "davidlaidedit", "cbum", "chrisBumstead",
        "testosterone", "testosteron", "тестостерон",
        "disciplina", "discipline", "diciplina",
        "motivacion", "motivacionpersonal", "motivation", "gymmotivation",
        "mentalidad", "mentality", "mindset",
        "enfoque", "desarrollopersonal", "selfimprovement",
        "exitopersonal", "exito", "inspiracion", "inspiration",
        "modoguerra", "frasesmotivadoras", "frasestemachmotibadoras",
        "superacion", "superacionpersonal", "superación",
        "stoicism", "winner", "discypline",
        "temach", "rocky", "rockybalboa", "rockymotivation",
        "briantracy", "seminariofenix", "nohayningunmañana",
    ],
    "moda": [
        # Fashion core (originals)
        "moda", "outfit", "fashion", "ootd", "ropa", "estilo",
        "tendencia", "look", "aesthetic", "streetwear", "thrift",
        "haul", "styling", "closet", "vintage",
        "outfitoftheday", "lookdeldia", "outfitideas", "fashionista",
        "style", "styleinspo", "fashiontiktok", "modafemenina", "modamasculina",
        "ropademujer", "ropahombre", "tiktokfashion", "fashiontrends",
        "fashioninspo", "outfitinspo", "modaurbana", "streetstyle",
        "fashionblogger", "fashiontok", "outfitgoals", "modaespañola",
        "modamexico", "modacolombia", "modaargentina", "modachile",
        "vintageoutfit", "secondhand", "thrifthaul", "thrifting",
        "shein", "zara", "h&m", "bershka", "pullandbear", "mango",
        "grwm", "getreadywithme", "gettingready", "morningroutine",
        "fashionweek", "runway", "desfile", "pasarela",
        "tendencias2026", "trends2026", "fashiontrends2026",
        "slowfashion", "sustainablefashion", "modasostenible",
        "modatiktok", "fashionlover", "fashionaddict",
        # New tags from real NICHE videos
        "fashionhacks", "closetcapsula", "clothes", "fall", "otoñoinvierno",
        "outfitsdelluvia", "rainydayoutfit", "pantalones", "pantalonesbasicos",
        "recomendaciondepantalones", "tendencias", "trending", "barbie",
        # UGC / Creator
        "ugccreator", "ugccontentcreator", "ugccommunity", "contentcreator",
        "perfumeugc", "ugcperfume",
        # Makeup and beauty
        "makeup", "maquillaje", "beauty", "belleza", "skincare",
        "makeuptutorial", "tutorialmaquillaje", "makeuplook", "makeupartist",
        "beautytips", "tipsdebelleza", "glowup", "selfcare", "cuidadopersonal",
        "skincareroutine", "rutinadebelleza", "makeupinspo", "makeuplover",
        "cosmetics", "cosmeticos", "makeuphaul", "beautyhaul",
        "sephorahaul", "ultahaul", "makeupoftheday", "motd",
        "makeupaddict", "beautyguru", "beautytiktok", "makeuptiktok",
        "lipstick", "labial", "mascara", "rimel", "eyeshadow", "sombras",
        "foundation", "base", "contour", "blush", "rubor",
        "drinkingmyskincare", "jugoterapia", "jugos",
        # Wellness and manifestation
        "wellness", "bienestar", "wellnesstips", "tipsdebienestar",
        "manifestacion", "manifestation", "manifesting", "lawofattraction",
        "leydelaatraccion", "abundancia", "abundance", "mindfulness",
        "atenciónplena", "meditacion", "meditation", "energia", "energy",
        "vibracion", "vibration", "positivevibes", "buenasvibraciones",
        "gratitud", "gratitude", "affirmations", "afirmaciones",
        "thatgirl", "thatgirlaesthetic", "itgirl", "girlboss",
        "levelup", "glowupchallenge", "transformation", "transformacion",
        "selfimprovement", "mejorapersonal", "selfgrowth", "crecimientopersonal",
        "selflove", "amorpropio", "confidence", "confianza",
        "manifest", "manifestar", "manifestardeseos", "afirmacionesroboticas",
        "autoconcepto", "atraerabundancia", "aura", "mujermagnetica",
        # Self-help and personal development
        "autoayuda", "desarrollopersonal", "superacion",
        "habitos", "habits", "disciplina", "discipline", "motivacion", "motivation",
        "productividad", "productivity", "exito", "success", "metas", "goals",
        "coaching", "lifecoach", "mentoría", "mentor",
        "librosdeautoayuda", "librosqueinspiran", "recomendacioneslibros",
        "lecturas", "booktok", "bookrecommendations",
        "mujer", "mujerelegante", "girltips", "girlsthings", "girlies", "girls",
        "consejosparamujeres", "tipsforgirls", "consejos", "tips",
        "higienefemenina", "saludfemenina", "bienestarmujeres",
        "empoderamiento", "empowerment", "liderazgo", "leadership",
        "mindset", "pensamientopositivo", "positivity",
        "amor", "love", "relaciones", "relationships",
        "espiritualidad", "spirituality", "jovenescristianos",
        "glowuptips", "mejorversion", "bestversion",
    ],
    # Generic initial set — to be refined with real hashtags after the first
    # finanzas_01 sessions, the same way it was done with fitness.
    "finanzas": [
        "finanzas", "finance", "dinero", "money", "inversion", "inversión",
        "invertir", "investing", "emprendimiento", "entrepreneur", "remoteworker", "freelance",
        "emprendedor", "negocio", "negocios", "business", "finanzaspersonales",
        "libertadfinanciera", "financialfreedom", "ahorro", "ahorrar",
        "criptomonedas", "crypto", "bitcoin", "trading", "bolsa", "mentalidad",
        "educacionfinanciera", "riqueza", "wealth", "pasiveincome", "eeuu", "sueñoamericano",
        "ingresopasivo", "sidehustle", "estadosunidos", "economia", "economy", "finanzassostenibles", "sustainablefinance",
        "usa", "millonario", "ambicion", "negociosonline", "negociosdigitales", "marketingdigital",
        "ahorrointeligente", "inversionesinteligentes", "tradingonline", "ethereum", "forextrading", "bolsadevalores",
        # E-commerce and online sales
        "dropshipping", "ecommerce", "shopify", "tiendaonline", "ventasonline", "comercioelectronico",
        "amazon", "amazonventas", "amazonfba", "mercadolibre", "aliexpress",
        "ventasdigitales", "negociodigital", "emprendimientodigital",
        # AI and automation
        "ia", "inteligenciaartificial", "chatgpt", "automatizacion", "automation",
        # Marketing and sales
        "marketingonline", "funnel", "embudodeventas",
        "copywriting", "ads", "publicidad", "facebook ads", "googleads",
        # Content and creators
        "contentcreator", "creadordecontenido", "influencer", "monetizacion",
        # Lifestyle and motivation
        "wealthylifestyle", "rich", "success", "billionaire", "luxury",
        "exito", "motivacion", "discipline", "disciplina",
        # Specific businesses
        "hotmart", "afiliados", "affiliatemarketing", "cursoonline",
        "infoproductos", "productodigital",
    ],
    "control": [],
}


def get_keywords(profile: str) -> list[str]:
    """Keywords for a profile id such as ``fitness_02``; empty for controls."""
    base = profile.split("_")[0]
    return PROFILE_KEYWORDS.get(profile) or PROFILE_KEYWORDS.get(base, [])
