# -*- coding: utf-8 -*-
"""
Centralized Country Intelligence & Localization Registry for LeadFinder AI.
Defines metadata, calling codes, TLDs, localized contact paths, major cities,
language codes, phone validation rules, and keyword synonyms for all 31 supported markets.
"""

from typing import Dict, List, Any

COUNTRY_CONFIGS: Dict[str, Dict[str, Any]] = {
    "DE": {
        "code": "DE",
        "name": "Germany",
        "native": "Deutschland",
        "languages": ["de", "en"],
        "countryCallingCode": "+49",
        "searchDomains": [".de"],
        "cities": [
            "Berlin", "Munich", "Hamburg", "Frankfurt", "Cologne",
            "Stuttgart", "Dusseldorf", "Leipzig", "Dortmund", "Dresden",
            "Nuremberg", "Bremen", "Hanover", "Essen", "Bonn"
        ],
        "contactPaths": [
            "/kontakt", "/impressum", "/ueber-uns", "/about",
            "/team", "/standorte", "/anfahrt"
        ],
        "phonePrefix": "+49",
        "phoneMinDigits": 8,
        "phoneMaxDigits": 13,
        "synonyms": {
            "dentist": ["Zahnarzt", "Zahnarztpraxis", "Zahnklinik", "Dentist", "Kieferorthopaede"],
            "lawyer": ["Rechtsanwalt", "Anwalt", "Kanzlei", "Fachanwalt", "Notar", "Lawyer"],
            "doctor": ["Arzt", "Arztpraxis", "Facharzt", "Klinik", "Medizinisches Versorgungszentrum", "MVZ"],
            "accountant": ["Steuerberater", "Wirtschaftspruefer", "Buchhalter", "Steuerkanzlei"],
            "real_estate": ["Immobilienmakler", "Immobilien", "Makler", "Hausverwaltung"],
            "tech": ["Softwareentwicklung", "IT-Dienstleister", "Webagentur", "Digitalagentur", "Softwareunternehmen", "Systemhaus"],
            "marketing": ["Marketingagentur", "Werbeagentur", "Digitalagentur", "SEO Agentur"],
            "plumber": ["Sanitaer", "Klempner", "Heizungsbau", "Installateur"],
            "restaurant": ["Restaurant", "Gaststaette", "Bistro", "Cafe"]
        },
        "defaultSources": ["denue", "overpass", "web_discovery", "official_websites"]
    },
    "NL": {
        "code": "NL",
        "name": "Netherlands",
        "native": "Nederland",
        "languages": ["nl", "en"],
        "countryCallingCode": "+31",
        "searchDomains": [".nl"],
        "cities": [
            "Amsterdam", "Rotterdam", "The Hague", "Utrecht", "Eindhoven",
            "Groningen", "Tilburg", "Almere", "Breda", "Nijmegen",
            "Haarlem", "Arnhem", "Amersfoort", "Enschede", "Delft"
        ],
        "contactPaths": [
            "/contact", "/over-ons", "/team", "/locaties",
            "/onze-praktijk", "/wie-zijn-wij", "/bereikbaarheid"
        ],
        "phonePrefix": "+31",
        "phoneMinDigits": 9,
        "phoneMaxDigits": 11,
        "synonyms": {
            "dentist": ["Tandarts", "Tandartspraktijk", "Mondhygienist", "Tandheelkunde"],
            "lawyer": ["Advocaat", "Advocatenkantoor", "Juridisch Adviseur", "Notaris"],
            "doctor": ["Huisarts", "Huisartsenpraktijk", "Kliniek", "Medisch Centrum"],
            "accountant": ["Boekhouder", "Accountant", "Administratiekantoor", "Belastingadviseur"],
            "real_estate": ["Makelaar", "Makelaardij", "Vastgoed", "Woningmakelaar"],
            "tech": ["Softwarebedrijf", "Webdesign Bureau", "IT Dienstverlener", "Digitaal Bureau", "Softwareontwikkeling"],
            "marketing": ["Marketingbureau", "Online Marketing", "Reclamebureau", "SEO Bureau"],
            "plumber": ["Loodgieter", "Installatiebedrijf", "Verwarmingsmonteur"],
            "restaurant": ["Restaurant", "Eetcafe", "Bistro", "Lunchroom"]
        }
    },
    "US": {
        "code": "US",
        "name": "United States",
        "native": "United States",
        "languages": ["en", "es"],
        "countryCallingCode": "+1",
        "searchDomains": [".com", ".org", ".net", ".us"],
        "cities": [
            "New York", "Los Angeles", "Chicago", "Houston", "Miami",
            "San Francisco", "Dallas", "Austin", "Atlanta", "Seattle",
            "Boston", "Denver", "Phoenix", "Philadelphia", "San Diego"
        ],
        "contactPaths": [
            "/contact", "/contact-us", "/about", "/about-us",
            "/team", "/leadership", "/locations", "/our-firm"
        ],
        "phonePrefix": "+1",
        "phoneMinDigits": 10,
        "phoneMaxDigits": 11,
        "synonyms": {
            "dentist": ["Dentist", "Dental Clinic", "Dental Practice", "Orthodontist", "Family Dentistry"],
            "lawyer": ["Lawyer", "Attorney", "Law Firm", "Legal Counsel", "Attorneys at Law"],
            "doctor": ["Doctor", "Physician", "Medical Clinic", "Healthcare Center", "Family Practice"],
            "accountant": ["Accountant", "CPA", "Accounting Firm", "Tax Preparer", "Bookkeeper"],
            "real_estate": ["Real Estate Agency", "Realtor", "Real Estate Broker", "Property Management"],
            "tech": ["Software Company", "IT Services", "Web Development", "Tech Agency", "App Developers"],
            "marketing": ["Marketing Agency", "Digital Marketing", "Advertising Agency", "SEO Agency"],
            "plumber": ["Plumber", "Plumbing Services", "HVAC Contractor", "Emergency Plumbing"],
            "restaurant": ["Restaurant", "Diner", "Bistro", "Grill", "Eatery"]
        }
    },
    "UK": {
        "code": "UK",
        "name": "United Kingdom",
        "native": "United Kingdom",
        "languages": ["en"],
        "countryCallingCode": "+44",
        "searchDomains": [".co.uk", ".uk", ".org.uk"],
        "cities": [
            "London", "Manchester", "Birmingham", "Leeds", "Glasgow",
            "Liverpool", "Edinburgh", "Bristol", "Sheffield", "Newcastle",
            "Cardiff", "Nottingham", "Belfast", "Southampton", "Leicester"
        ],
        "contactPaths": [
            "/contact", "/contact-us", "/about-us", "/our-team",
            "/find-us", "/enquiries", "/locations"
        ],
        "phonePrefix": "+44",
        "phoneMinDigits": 10,
        "phoneMaxDigits": 11,
        "synonyms": {
            "dentist": ["Dentist", "Dental Surgery", "Dental Practice", "Private Dentist"],
            "lawyer": ["Solicitor", "Law Firm", "Solicitors", "Barrister", "Legal Services"],
            "doctor": ["GP Surgery", "Doctor", "Medical Practice", "Health Centre", "Private Clinic"],
            "accountant": ["Chartered Accountant", "Accountancy Practice", "Tax Advisor", "Bookkeeping"],
            "real_estate": ["Estate Agent", "Letting Agent", "Property Consultant", "Commercial Property"],
            "tech": ["Software House", "IT Support", "Web Design Agency", "Tech Consultancy", "Digital Studio"],
            "marketing": ["Marketing Agency", "Digital Marketing", "Creative Agency", "PR Agency"],
            "plumber": ["Plumber", "Gas Safe Engineer", "Heating Engineer", "Drainage Specialist"],
            "restaurant": ["Restaurant", "Pub", "Gastropub", "Bistro", "Eatery"]
        }
    },
    "CA": {
        "code": "CA",
        "name": "Canada",
        "native": "Canada",
        "languages": ["en", "fr"],
        "countryCallingCode": "+1",
        "searchDomains": [".ca"],
        "directories": ["411.ca", "canada411.ca", "yellowpages.ca"],
        "cities": [
            "Toronto", "Vancouver", "Montreal", "Calgary", "Ottawa",
            "Edmonton", "Winnipeg", "Quebec City", "Hamilton", "Halifax",
            "Victoria", "Mississauga", "London", "Kitchener"
        ],
        "contactPaths": [
            "/contact", "/contact-us", "/about", "/about-us",
            "/notre-equipe", "/nous-joindre", "/locations"
        ],
        "phonePrefix": "+1",
        "phoneMinDigits": 10,
        "phoneMaxDigits": 11,
        "synonyms": {
            "dentist": ["Dentist", "Dental Clinic", "Dentiste", "Clinique Dentaire"],
            "lawyer": ["Lawyer", "Attorney", "Avocat", "Law Firm", "Cabinet d'avocats"],
            "doctor": ["Doctor", "Medical Clinic", "Medecin", "Clinique Medicale"],
            "accountant": ["Chartered Professional Accountant", "CPA", "Comptable", "Accounting Firm"],
            "real_estate": ["Real Estate Broker", "Courtier Immobilier", "Realtor", "Real Estate Agency"],
            "tech": ["Software Development", "IT Services", "Web Agency", "Agence Web"],
            "marketing": ["Marketing Agency", "Agence Marketing", "Digital Agency"]
        }
    },
    "AU": {
        "code": "AU",
        "name": "Australia",
        "native": "Australia",
        "languages": ["en"],
        "countryCallingCode": "+61",
        "searchDomains": [".com.au", ".au", ".net.au"],
        "directories": ["ozbargain.com.au", "yellowpages.com.au", "truelocal.com.au"],
        "cities": [
            "Sydney", "Melbourne", "Brisbane", "Perth", "Adelaide",
            "Gold Coast", "Canberra", "Newcastle", "Wollongong", "Hobart",
            "Geelong", "Townsville", "Cairns", "Darwin"
        ],
        "contactPaths": [
            "/contact", "/contact-us", "/about", "/about-us",
            "/our-people", "/locations", "/find-us"
        ],
        "phonePrefix": "+61",
        "phoneMinDigits": 9,
        "phoneMaxDigits": 10,
        "synonyms": {
            "dentist": ["Dentist", "Dental Clinic", "Dental Care", "Dental Surgery"],
            "lawyer": ["Lawyer", "Solicitor", "Law Firm", "Barristers and Solicitors"],
            "doctor": ["Doctor", "Medical Centre", "GP", "General Practice"],
            "accountant": ["Chartered Accountant", "CPA Australia", "Tax Agent", "Bookkeeping"],
            "real_estate": ["Real Estate Agent", "Buyers Agent", "Property Management"],
            "tech": ["Software Agency", "IT Support", "Web Developers", "Digital Agency"],
            "marketing": ["Marketing Agency", "Digital Agency", "SEO Agency"]
        }
    },
    "NZ": {
        "code": "NZ",
        "name": "New Zealand",
        "native": "New Zealand / Aotearoa",
        "languages": ["en", "mi"],
        "countryCallingCode": "+64",
        "searchDomains": [".co.nz", ".nz", ".org.nz", ".net.nz"],
        "cities": [
            "Auckland", "Wellington", "Christchurch", "Hamilton", "Tauranga",
            "Dunedin", "Palmerston North", "Nelson", "Napier", "Hastings",
            "Rotorua", "New Plymouth", "Whangarei", "Invercargill", "Blenheim",
            "Ashburton", "Timaru", "Waihi", "Queenstown", "Masterton", "Gisborne"
        ],
        "contactPaths": [
            "/contact", "/contact-us", "/about", "/about-us",
            "/our-people", "/our-team", "/locations", "/find-us"
        ],
        "phonePrefix": "+64",
        "phoneMinDigits": 8,
        "phoneMaxDigits": 10,
        "synonyms": {
            "lawyer": ["Barrister", "Solicitor", "Lawyer", "Barristers and Solicitors", "Law Practice", "Legal Counsel"],
            "plumber": ["Plumber", "Plumbing", "Drainlayer", "Gasfitter", "Plumbing Services"],
            "accountant": ["Chartered Accountant", "CA ANZ", "Accounting Services", "Tax Specialist", "Bookkeeper"],
            "real_estate": ["Real Estate", "Property Management", "Realtor", "Real Estate Agent"],
            "tech": ["Software Developer", "IT Services", "Tech Consulting", "Web Design", "Digital Agency"],
            "doctor": ["Doctor", "General Practitioner", "Medical Centre", "Health Clinic"],
            "dentist": ["Dentist", "Dental Practice", "Dental Clinic", "Dental Care"],
            "consultant": ["Business Consultant", "Advisory", "Management Consultant"],
            "builder": ["Builder", "Construction", "Contractor", "Commercial Building"]
        },
        "defaultSources": ["overpass", "web_discovery", "mega_scraper", "local_commercial_index"]
    },
    "FR": {
        "code": "FR",
        "name": "France",
        "native": "France",
        "languages": ["fr"],
        "countryCallingCode": "+33",
        "searchDomains": [".fr"],
        "cities": [
            "Paris", "Lyon", "Marseille", "Toulouse", "Nice",
            "Nantes", "Strasbourg", "Bordeaux", "Lille", "Rennes",
            "Montpellier", "Toulon", "Grenoble", "Dijon"
        ],
        "contactPaths": [
            "/contact", "/contactez-nous", "/a-propos", "/mentions-legales",
            "/notre-equipe", "/qui-sommes-nous", "/nos-agences"
        ],
        "phonePrefix": "+33",
        "phoneMinDigits": 9,
        "phoneMaxDigits": 10,
        "synonyms": {
            "dentist": ["Dentiste", "Cabinet Dentaire", "Chirurgien Dentiste", "Centre Dentaire"],
            "lawyer": ["Avocat", "Cabinet d'Avocats", "Avocat au Barreau", "Conseil Juridique"],
            "doctor": ["Medecin", "Cabinet Medical", "Medecin Generaliste", "Clinique"],
            "accountant": ["Expert Comptable", "Cabinet d'Expertise Comptable", "Comptabilite"],
            "real_estate": ["Agence Immobiliere", "Immobilier", "Agent Immobilier"],
            "tech": ["Agence Web", "Agence Digitale", "Creation Site Internet", "Developpement Logiciel"],
            "marketing": ["Agence Marketing", "Agence de Communication", "Agence SEO"]
        }
    },
    "CH": {
        "code": "CH",
        "name": "Switzerland",
        "native": "Schweiz",
        "languages": ["de", "fr", "it", "en"],
        "countryCallingCode": "+41",
        "searchDomains": [".ch"],
        "cities": [
            "Zurich", "Geneva", "Bern", "Basel", "Lausanne",
            "Lucerne", "St. Gallen", "Lugano", "Winterthur", "Biel"
        ],
        "contactPaths": [
            "/kontakt", "/contact", "/contatti", "/ueber-uns",
            "/impressum", "/a-propos", "/team"
        ],
        "phonePrefix": "+41",
        "phoneMinDigits": 9,
        "phoneMaxDigits": 10,
        "synonyms": {
            "dentist": ["Zahnarzt", "Medecin-dentiste", "Dentista", "Zahnarztpraxis"],
            "lawyer": ["Rechtsanwalt", "Avocat", "Avvocato", "Anwaltskanzlei"],
            "doctor": ["Arzt", "Medecin", "Medico", "Arztpraxis"],
            "accountant": ["Treuhand", "Fiduciaire", "Fiduciaria", "Steuerberater"],
            "real_estate": ["Immobilien", "Regie Immobiliere", "Immobiliare"],
            "tech": ["Softwareentwicklung", "IT Dienstleistungen", "Webagentur"]
        }
    },
    "SG": {
        "code": "SG",
        "name": "Singapore",
        "native": "Singapore",
        "languages": ["en", "zh", "ms", "ta"],
        "countryCallingCode": "+65",
        "searchDomains": [".com.sg", ".sg"],
        "cities": ["Singapore Central", "Jurong", "Tampines", "Woodlands", "Bedok", "Orchard", "Marina Bay"],
        "contactPaths": ["/contact", "/contact-us", "/about-us", "/our-team", "/locations"],
        "phonePrefix": "+65",
        "phoneMinDigits": 8,
        "phoneMaxDigits": 8,
        "synonyms": {
            "dentist": ["Dentist", "Dental Clinic", "Dental Surgery"],
            "lawyer": ["Law Firm", "Advocate & Solicitor", "Legal Practice"],
            "doctor": ["Clinic", "General Practitioner", "Medical Centre"],
            "accountant": ["Chartered Accountant", "Accounting Firm", "Corporate Services"],
            "real_estate": ["Property Agent", "Real Estate Agency", "Realtor"],
            "tech": ["Software Company", "IT Solutions", "Web Design Agency"]
        }
    },
    "AE": {
        "code": "AE",
        "name": "United Arab Emirates",
        "native": "الإمارات",
        "languages": ["ar", "en"],
        "countryCallingCode": "+971",
        "searchDomains": [".ae"],
        "cities": ["Dubai", "Abu Dhabi", "Sharjah", "Ajman", "Ras Al Khaimah", "Fujairah", "Al Ain"],
        "contactPaths": ["/contact", "/contact-us", "/about", "/about-us", "/locations", "/find-us"],
        "phonePrefix": "+971",
        "phoneMinDigits": 9,
        "phoneMaxDigits": 10,
        "synonyms": {
            "dentist": ["Dental Clinic Dubai", "Dentist", "Dental Center", "طبيب أسنان"],
            "lawyer": ["Law Firm Dubai", "Legal Consultants", "Advocates", "محامي"],
            "doctor": ["Medical Clinic", "Polyclinic", "Hospital Dubai", "عيادة طبية"],
            "accountant": ["Auditing Firm", "Accounting Services", "Tax Consultants Dubai"],
            "real_estate": ["Real Estate Dubai", "Property Management", "Real Estate Broker"],
            "tech": ["Software Company Dubai", "IT Solutions", "Web Development Agency"]
        }
    },
    "JP": {
        "code": "JP",
        "name": "Japan",
        "native": "日本",
        "languages": ["ja"],
        "countryCallingCode": "+81",
        "searchDomains": [".co.jp", ".jp", ".ne.jp"],
        "cities": ["Tokyo", "Osaka", "Nagoya", "Fukuoka", "Sapporo", "Yokohama", "Kyoto", "Kobe"],
        "contactPaths": ["/お問い合わせ", "/会社概要", "/contact", "/about", "/アクセス", "/企業情報"],
        "phonePrefix": "+81",
        "phoneMinDigits": 9,
        "phoneMaxDigits": 11,
        "synonyms": {
            "dentist": ["歯科医院", "歯医者", "デンタルクリニック", "歯科"],
            "lawyer": ["弁護士事務所", "法律事務所", "弁護士"],
            "doctor": ["クリニック", "病院", "内科", "医院"],
            "accountant": ["税理士事務所", "公認会計士", "会計事務所"],
            "real_estate": ["不動産会社", "不動産", "宅地建物取引"],
            "tech": ["システム開発", "Web制作会社", "IT企業", "ソフトウェア開発"]
        }
    },
    "FI": {
        "code": "FI",
        "name": "Finland",
        "native": "Suomi",
        "languages": ["fi", "sv", "en"],
        "countryCallingCode": "+358",
        "searchDomains": [".fi"],
        "cities": ["Helsinki", "Espoo", "Tampere", "Vantaa", "Oulu", "Turku", "Jyvaskyla", "Lahti"],
        "contactPaths": ["/yhteystiedot", "/ota-yhteytta", "/tietoa-meista", "/contact", "/about"],
        "phonePrefix": "+358",
        "phoneMinDigits": 7,
        "phoneMaxDigits": 10,
        "synonyms": {
            "dentist": ["Hammaslaakari", "Hammasklinikka", "Hammashoito"],
            "lawyer": ["Asianajotoimisto", "Lakimies", "Asianajaja"],
            "doctor": ["Laakarikeskus", "Laakari", "Terveyskeskus"],
            "accountant": ["Tilitoimisto", "Kirjanpito", "Tilintarkastus"],
            "real_estate": ["Kiinteistonvalitys", "Kiinteistot", "Asunnot"],
            "tech": ["Ohjelmistokehitys", "IT-palvelut", "Verkkosivut"]
        }
    },
    "DK": {
        "code": "DK",
        "name": "Denmark",
        "native": "Danmark",
        "languages": ["da", "en"],
        "countryCallingCode": "+45",
        "searchDomains": [".dk"],
        "cities": ["Copenhagen", "Aarhus", "Odense", "Aalborg", "Esbjerg", "Randers", "Kolding"],
        "contactPaths": ["/kontakt", "/om-os", "/team", "/contact", "/about"],
        "phonePrefix": "+45",
        "phoneMinDigits": 8,
        "phoneMaxDigits": 8,
        "synonyms": {
            "dentist": ["Tandlaege", "Tandklinik", "Tandpleje"],
            "lawyer": ["Advokat", "Advokatfirma", "Juridisk Raadgivning"],
            "doctor": ["Laege", "Laegepraksis", "Klinik"],
            "accountant": ["Revisor", "Revisionsfirma", "Bogforing"],
            "real_estate": ["Ejendomsmaegler", "Bolig", "Ejendomme"],
            "tech": ["Softwareudvikling", "Webbureau", "IT-bureau"]
        }
    },
    "SE": {
        "code": "SE",
        "name": "Sweden",
        "native": "Sverige",
        "languages": ["sv", "en"],
        "countryCallingCode": "+46",
        "searchDomains": [".se"],
        "cities": ["Stockholm", "Gothenburg", "Malmo", "Uppsala", "Vasteras", "Orebro", "Linkoping", "Helsingborg"],
        "contactPaths": ["/kontakt", "/om-oss", "/vart-team", "/contact", "/about"],
        "phonePrefix": "+46",
        "phoneMinDigits": 7,
        "phoneMaxDigits": 10,
        "synonyms": {
            "dentist": ["Tandlakare", "Tandklinik", "Tandvard"],
            "lawyer": ["Advokat", "Advokatbyra", "Jurist"],
            "doctor": ["Lakare", "Vardcentral", "Lakarmottagning"],
            "accountant": ["Redovisningsbyra", "Revisor", "Bokforing"],
            "real_estate": ["Fastighetsmaklare", "Maklare", "Fastigheter"],
            "tech": ["Webbyra", "IT-konsult", "Systemutveckling"]
        }
    },
    "NO": {
        "code": "NO",
        "name": "Norway",
        "native": "Norge",
        "languages": ["no", "en"],
        "countryCallingCode": "+47",
        "searchDomains": [".no"],
        "cities": ["Oslo", "Bergen", "Trondheim", "Stavanger", "Drammen", "Fredrikstad", "Kristiansand", "Tromso"],
        "contactPaths": ["/kontakt", "/om-oss", "/ansatte", "/contact", "/about"],
        "phonePrefix": "+47",
        "phoneMinDigits": 8,
        "phoneMaxDigits": 8,
        "synonyms": {
            "dentist": ["Tannlege", "Tannklinikk", "Tannhelse"],
            "lawyer": ["Advokat", "Advokatfirma", "Jurist"],
            "doctor": ["Lege", "Legesenter", "Legekontor"],
            "accountant": ["Regnskapsforer", "Revisjon", "Regnskapsbyra"],
            "real_estate": ["Eiendomsmegler", "Megler", "Eiendom"],
            "tech": ["Programvareutvikling", "Webbyra", "IT-selskap"]
        }
    },
    "IE": {
        "code": "IE",
        "name": "Ireland",
        "native": "Ireland",
        "languages": ["en", "ga"],
        "countryCallingCode": "+353",
        "searchDomains": [".ie"],
        "cities": ["Dublin", "Cork", "Limerick", "Galway", "Waterford", "Drogheda", "Dundalk"],
        "contactPaths": ["/contact", "/contact-us", "/about-us", "/team", "/find-us"],
        "phonePrefix": "+353",
        "phoneMinDigits": 8,
        "phoneMaxDigits": 10,
        "synonyms": {
            "dentist": ["Dentist", "Dental Surgery", "Dental Practice Ireland"],
            "lawyer": ["Solicitor", "Law Firm", "Legal Practice Dublin"],
            "doctor": ["GP Surgery", "Doctor", "Medical Clinic"],
            "accountant": ["Chartered Accountant", "Tax Advisor", "Accountancy"],
            "real_estate": ["Estate Agent", "Auctioneer", "Property Management"]
        }
    },
    "BE": {
        "code": "BE",
        "name": "Belgium",
        "native": "België",
        "languages": ["nl", "fr", "de", "en"],
        "countryCallingCode": "+32",
        "searchDomains": [".be"],
        "cities": ["Brussels", "Antwerp", "Ghent", "Charleroi", "Liege", "Bruges", "Namur", "Leuven"],
        "contactPaths": ["/contact", "/contactez-nous", "/over-ons", "/a-propos", "/team"],
        "phonePrefix": "+32",
        "phoneMinDigits": 8,
        "phoneMaxDigits": 9,
        "synonyms": {
            "dentist": ["Tandarts", "Dentiste", "Cabinet Dentaire"],
            "lawyer": ["Advocaat", "Avocat", "Cabinet d'Avocats"],
            "doctor": ["Huisarts", "Medecin", "Cabinet Medical"],
            "accountant": ["Boekhouder", "Expert-Comptable", "Accountant"],
            "real_estate": ["Vastgoedmakelaar", "Agence Immobiliere", "Immo"]
        }
    },
    "AT": {
        "code": "AT",
        "name": "Austria",
        "native": "Österreich",
        "languages": ["de", "en"],
        "countryCallingCode": "+43",
        "searchDomains": [".at"],
        "cities": ["Vienna", "Graz", "Linz", "Salzburg", "Innsbruck", "Klagenfurt", "Villach", "Wels"],
        "contactPaths": ["/kontakt", "/impressum", "/ueber-uns", "/team", "/standort"],
        "phonePrefix": "+43",
        "phoneMinDigits": 8,
        "phoneMaxDigits": 13,
        "synonyms": {
            "dentist": ["Zahnarzt", "Zahnarztpraxis", "Zahnklinik Wien"],
            "lawyer": ["Rechtsanwalt", "Anwalt", "Rechtsanwaltskanzlei"],
            "doctor": ["Arzt", "Facharzt", "Gruppenpraxis", "Ordination"],
            "accountant": ["Steuerberater", "Wirtschaftspruefer", "Buchhalter"],
            "real_estate": ["Immobilientreuhaender", "Immobilienmakler", "Makler"]
        }
    },
    "IT": {
        "code": "IT",
        "name": "Italy",
        "native": "Italia",
        "languages": ["it"],
        "countryCallingCode": "+39",
        "searchDomains": [".it"],
        "cities": ["Rome", "Milan", "Naples", "Turin", "Florence", "Bologna", "Palermo", "Genoa", "Venice", "Verona"],
        "contactPaths": ["/contatti", "/chi-siamo", "/dove-siamo", "/nostro-team", "/contact"],
        "phonePrefix": "+39",
        "phoneMinDigits": 8,
        "phoneMaxDigits": 11,
        "synonyms": {
            "dentist": ["Dentista", "Studio Dentistico", "Odontoiatra", "Clinica Dentale"],
            "lawyer": ["Avvocato", "Studio Legale", "Avvocati", "Consulenza Legale"],
            "doctor": ["Medico", "Studio Medico", "Poliambulatorio", "Dottore"],
            "accountant": ["Commercialista", "Studio Commercialista", "Consulente Fiscale"],
            "real_estate": ["Agenzia Immobiliare", "Immobiliare", "Agente Immobiliare"],
            "tech": ["Agenzia Web", "Sviluppo Software", "Web Agency Milano", "Software House"]
        }
    },
    "ES": {
        "code": "ES",
        "name": "Spain",
        "native": "España",
        "languages": ["es", "ca", "gl", "eu"],
        "countryCallingCode": "+34",
        "searchDomains": [".es"],
        "cities": ["Madrid", "Barcelona", "Valencia", "Seville", "Zaragoza", "Malaga", "Murcia", "Palma", "Bilbao", "Alicante"],
        "contactPaths": ["/contacto", "/contactanos", "/quienes-somos", "/aviso-legal", "/sobre-nosotros", "/donde-estamos"],
        "phonePrefix": "+34",
        "phoneMinDigits": 9,
        "phoneMaxDigits": 9,
        "synonyms": {
            "dentist": ["Dentista", "Clinica Dental", "Odontologo", "Salud Dental"],
            "lawyer": ["Abogado", "Bufete de Abogados", "Despacho de Abogados", "Asesoria Juridica"],
            "doctor": ["Medico", "Clinica Medica", "Centro Medico", "Consulta Medica"],
            "accountant": ["Asesor Fiscal", "Gestoria", "Contable", "Auditoria"],
            "real_estate": ["Inmobiliaria", "Agencia Inmobiliaria", "Agente Inmobiliario"],
            "tech": ["Agencia de Marketing", "Diseno Web", "Desarrollo de Software", "Agencia Digital"]
        }
    },
    "PT": {
        "code": "PT",
        "name": "Portugal",
        "native": "Portugal",
        "languages": ["pt"],
        "countryCallingCode": "+351",
        "searchDomains": [".pt"],
        "cities": ["Lisbon", "Porto", "Vila Nova de Gaia", "Amadora", "Braga", "Funchal", "Coimbra", "Setubal", "Faro"],
        "contactPaths": ["/contactos", "/sobre-nos", "/quem-somos", "/onde-estamos", "/contact"],
        "phonePrefix": "+351",
        "phoneMinDigits": 9,
        "phoneMaxDigits": 9,
        "synonyms": {
            "dentist": ["Dentista", "Clinica Dentaria", "Medico Dentista"],
            "lawyer": ["Advogado", "Sociedade de Advogados", "Escritorio de Advogados"],
            "doctor": ["Medico", "Clinica Medica", "Consultorio Medico"],
            "accountant": ["Contabilista", "Gabinete de Contabilidade", "TOC"],
            "real_estate": ["Imobiliaria", "Agencia Imobiliaria", "Consultor Imobiliario"],
            "tech": ["Agencia Web", "Desenvolvimento de Software", "Agencia Digital"]
        }
    },
    "PL": {
        "code": "PL",
        "name": "Poland",
        "native": "Polska",
        "languages": ["pl"],
        "countryCallingCode": "+48",
        "searchDomains": [".pl"],
        "cities": ["Warsaw", "Krakow", "Lodz", "Wroclaw", "Poznan", "Gdansk", "Szczecin", "Bydgoszcz", "Lublin", "Katowice"],
        "contactPaths": ["/kontakt", "/o-nas", "/o-firmie", "/zespol", "/contact"],
        "phonePrefix": "+48",
        "phoneMinDigits": 9,
        "phoneMaxDigits": 9,
        "synonyms": {
            "dentist": ["Stomatolog", "Dentysta", "Gabinet Stomatologiczny"],
            "lawyer": ["Adwokat", "Kancelaria Adwokacka", "Radca Prawny", "Kancelaria Prawna"],
            "doctor": ["Lekarz", "Przychodnia", "Centrum Medyczne", "Gabinet Lekarski"],
            "accountant": ["Biuro Rachunkowe", "Ksiegowosc", "Doradca Podatkowy"],
            "real_estate": ["Biuro Nieruchomosci", "Agencja Nieruchomosci", "Nieruchomosci"],
            "tech": ["Software House", "Agencja Interaktywna", "Tworzenie Stron"]
        }
    },
    "MX": {
        "code": "MX",
        "name": "Mexico",
        "native": "México",
        "languages": ["es"],
        "countryCallingCode": "+52",
        "searchDomains": [".com.mx", ".mx"],
        "cities": [
            "Mexico City", "Guadalajara", "Monterrey", "Puebla", "Tijuana",
            "Leon", "Juarez", "Zapopan", "Merida", "Queretaro",
            "San Luis Potosi", "Aguascalientes", "Hermosillo", "Cancun"
        ],
        "contactPaths": ["/contacto", "/contactanos", "/nosotros", "/quienes-somos", "/ubicacion"],
        "phonePrefix": "+52",
        "phoneMinDigits": 10,
        "phoneMaxDigits": 10,
        "synonyms": {
            "dentist": ["Dentista", "Clinica Dental", "Cirujano Dentista", "Consultorio Dental"],
            "lawyer": ["Abogados", "Despacho Juridico", "Bufete de Abogados", "Asesoria Legal"],
            "doctor": ["Medico", "Consultorio Medico", "Clinica", "Especialistas Medicos"],
            "accountant": ["Contadores Publicos", "Despacho Contable", "Asesoria Fiscal"],
            "real_estate": ["Inmobiliaria", "Bienes Raices", "Agencia Inmobiliaria"],
            "tech": ["Desarrollo de Software", "Agencia Digital", "Diseno Web Mexico"]
        },
        "defaultSources": ["denue", "overpass", "web_discovery", "official_websites"]
    },
    "IN": {
        "code": "IN",
        "name": "India",
        "native": "India",
        "languages": ["en", "hi"],
        "countryCallingCode": "+91",
        "searchDomains": [".in", ".co.in"],
        "cities": [
            "Delhi", "Mumbai", "Bangalore", "Chennai", "Hyderabad",
            "Kolkata", "Pune", "Ahmedabad", "Jaipur", "Surat",
            "Lucknow", "Chandigarh", "Indore", "Kochi", "Noida", "Gurgaon"
        ],
        "contactPaths": ["/contact", "/contact-us", "/about", "/about-us", "/our-team", "/branches"],
        "phonePrefix": "+91",
        "phoneMinDigits": 10,
        "phoneMaxDigits": 10,
        "synonyms": {
            "dentist": ["Dentist", "Dental Clinic", "Dental Care Centre", "Multi Specialty Dental"],
            "lawyer": ["Advocate", "Law Firm", "Legal Consultants", "High Court Advocates"],
            "doctor": ["Clinic", "Hospital", "Consultant Physician", "Diagnostic Centre"],
            "accountant": ["Chartered Accountant", "CA Firm", "Tax Consultants"],
            "real_estate": ["Real Estate Consultant", "Property Dealers", "Builders and Developers"],
            "tech": ["IT Company", "Software Development Company", "Web Design Agency"]
        }
    },
    "ZA": {
        "code": "ZA",
        "name": "South Africa",
        "native": "South Africa",
        "languages": ["en", "af", "zu", "xh"],
        "countryCallingCode": "+27",
        "searchDomains": [".co.za", ".za"],
        "cities": ["Johannesburg", "Cape Town", "Durban", "Pretoria", "Port Elizabeth", "Bloemfontein", "East London", "Sandton"],
        "contactPaths": ["/contact", "/contact-us", "/about", "/about-us", "/branches"],
        "phonePrefix": "+27",
        "phoneMinDigits": 9,
        "phoneMaxDigits": 9,
        "synonyms": {
            "dentist": ["Dentist", "Dental Practice", "Dental Surgery"],
            "lawyer": ["Attorney", "Law Firm", "Legal Practice"],
            "doctor": ["Doctor", "Medical Practice", "General Practitioner"],
            "accountant": ["Chartered Accountant SA", "Accounting Firm", "Bookkeepers"],
            "real_estate": ["Estate Agency", "Property Group", "Real Estate"]
        }
    },
    "BR": {
        "code": "BR",
        "name": "Brazil",
        "native": "Brasil",
        "languages": ["pt"],
        "countryCallingCode": "+55",
        "searchDomains": [".com.br", ".br"],
        "cities": [
            "Sao Paulo", "Rio de Janeiro", "Belo Horizonte", "Brasilia", "Curitiba",
            "Porto Alegre", "Salvador", "Fortaleza", "Recife", "Campinas", "Goiania"
        ],
        "contactPaths": ["/contato", "/fale-conosco", "/quem-somos", "/sobre", "/onde-estamos"],
        "phonePrefix": "+55",
        "phoneMinDigits": 10,
        "phoneMaxDigits": 11,
        "synonyms": {
            "dentist": ["Dentista", "Consultorio Odontologico", "Clinica Odontologica"],
            "lawyer": ["Advogado", "Escritorio de Advocacia", "Sociedade de Advogados"],
            "doctor": ["Medico", "Consultorio Medico", "Clinica Medica"],
            "accountant": ["Escritorio de Contabilidade", "Contador", "Contabilidade"],
            "real_estate": ["Imobiliaria", "Corretor de Imoveis", "Imoveis"],
            "tech": ["Desenvolvimento de Software", "Agencia Web", "Empresa de TI"]
        }
    },
    "HK": {
        "code": "HK",
        "name": "Hong Kong",
        "native": "香港",
        "languages": ["zh", "en"],
        "countryCallingCode": "+852",
        "searchDomains": [".com.hk", ".hk"],
        "cities": ["Central", "Kowloon", "Tsuen Wan", "Sha Tin", "Mong Kok", "Wan Chai", "Tsim Sha Tsui"],
        "contactPaths": ["/contact", "/contact-us", "/about-us", "/about", "/聯絡我們", "/關於我們"],
        "phonePrefix": "+852",
        "phoneMinDigits": 8,
        "phoneMaxDigits": 8,
        "synonyms": {
            "dentist": ["Dentist", "Dental Clinic", "牙科診所", "牙醫"],
            "lawyer": ["Solicitor", "Law Firm", "律師事務所", "律師"],
            "doctor": ["Doctor", "Medical Centre", "診所", "西醫"],
            "accountant": ["CPA", "Accounting Firm", "會計師事務所"],
            "real_estate": ["Real Estate Agency", "Property Agency", "地產代理"]
        }
    },
    "MY": {
        "code": "MY",
        "name": "Malaysia",
        "native": "Malaysia",
        "languages": ["ms", "en", "zh"],
        "countryCallingCode": "+60",
        "searchDomains": [".com.my", ".my"],
        "cities": ["Kuala Lumpur", "Penang", "Johor Bahru", "Petaling Jaya", "Shah Alam", "Ipoh", "Kuching", "Kota Kinabalu"],
        "contactPaths": ["/contact", "/contact-us", "/about-us", "/about", "/hubungi-kami"],
        "phonePrefix": "+60",
        "phoneMinDigits": 9,
        "phoneMaxDigits": 10,
        "synonyms": {
            "dentist": ["Klinik Gigi", "Dentist", "Dental Surgery"],
            "lawyer": ["Peguam", "Law Firm", "Advocates & Solicitors"],
            "doctor": ["Klinik", "Medical Clinic", "Doctor"],
            "accountant": ["Chartered Accountant", "Firma Perakaunan", "Tax Agent"],
            "real_estate": ["Real Estate Agency", "Agensi Hartanah", "Realtor"]
        }
    },
    "PH": {
        "code": "PH",
        "name": "Philippines",
        "native": "Pilipinas",
        "languages": ["en", "tl"],
        "countryCallingCode": "+63",
        "searchDomains": [".com.ph", ".ph"],
        "cities": ["Manila", "Quezon City", "Makati", "Cebu City", "Davao City", "Taguig", "Pasig", "Bacolod"],
        "contactPaths": ["/contact", "/contact-us", "/about", "/about-us", "/locations"],
        "phonePrefix": "+63",
        "phoneMinDigits": 10,
        "phoneMaxDigits": 10,
        "synonyms": {
            "dentist": ["Dentist", "Dental Clinic", "Dental Care"],
            "lawyer": ["Law Firm", "Attorney at Law", "Legal Counsel"],
            "doctor": ["Doctor", "Medical Clinic", "Healthcare Center"],
            "accountant": ["CPA Philippines", "Accounting Firm", "Auditing Services"],
            "real_estate": ["Real Estate Broker", "Realty", "Property Sales"]
        }
    },
    "GLOBAL": {
        "code": "GLOBAL",
        "name": "All Countries (Worldwide)",
        "native": "Worldwide",
        "languages": ["en"],
        "countryCallingCode": "+",
        "searchDomains": [".com", ".org", ".net", ".io", ".co"],
        "cities": ["New York", "London", "Dubai", "Singapore", "Tokyo", "Hong Kong", "Zurich", "Frankfurt", "Sydney", "Toronto", "Paris", "Berlin", "Mumbai"],
        "contactPaths": ["/contact", "/contact-us", "/about", "/about-us", "/team", "/locations"],
        "phonePrefix": "+",
        "phoneMinDigits": 8,
        "phoneMaxDigits": 15,
        "synonyms": {
            "dentist": ["Dentist", "Dental Clinic", "Dental Practice"],
            "lawyer": ["Lawyer", "Attorney", "Law Firm", "Legal Counsel"],
            "doctor": ["Doctor", "Medical Clinic", "Physician"],
            "accountant": ["Accountant", "Accounting Firm", "CPA"],
            "real_estate": ["Real Estate Agency", "Realtor", "Property Broker"],
            "tech": ["Software Company", "IT Services", "Tech Agency"],
            "forex": ["Forex Trader", "Forex Broker", "FX Trading", "Prop Trading Firm", "Currency Trading"]
        }
    }
}


def get_country_config(country_code: str) -> Dict[str, Any]:
    """Retrieves country metadata configuration with safe fallback."""
    code = (country_code or "GLOBAL").upper().strip()
    return COUNTRY_CONFIGS.get(code, COUNTRY_CONFIGS["GLOBAL"])


def get_localized_synonyms(niche: str, country_code: str) -> List[str]:
    """
    Returns localized keywords and synonyms for a given niche in a target country.
    If niche is empty, None, or generic, returns a comprehensive balanced spectrum
    of diverse professions, trades, leadership roles, and business categories.
    """
    cfg = get_country_config(country_code)
    niche_lower = (niche or "").strip().lower()

    generic_terms = {
        "", "all", "all businesses", "all businesses & professionals",
        "business", "businesses", "people", "professionals",
        "people & business professionals", "leads", "contacts", "director"
    }

    if not niche_lower or niche_lower in generic_terms:
        all_syns = []
        syn_dict = cfg.get("synonyms", {})
        # Collect top terms across diverse professional and business sectors
        for cat_key in ["lawyer", "plumber", "accountant", "real_estate", "tech", "doctor", "consultant", "builder", "marketing", "dentist"]:
            syns = syn_dict.get(cat_key, [])
            if syns:
                all_syns.extend(syns[:2])
        if not all_syns:
            all_syns = ["Barristers and Solicitors", "Plumbing Services", "Chartered Accountants", "Consultants", "Medical Centre", "Real Estate Agents", "Tech Services", "Contractors", "Business Services"]
        return list(dict.fromkeys(all_syns))

    # Map common niche concepts to key categories
    category_map = {
        "lawyer": ["lawyer", "attorney", "legal", "solicitor", "advocate", "barrister", "advocaat", "rechtsanwalt", "abogado", "avocat"],
        "plumber": ["plumber", "plumbing", "loodgieter", "klempner", "pipe", "drainlayer", "gasfitter"],
        "accountant": ["accountant", "cpa", "tax", "audit", "bookkeep", "boekhouder", "steuerberater", "comptable"],
        "doctor": ["doctor", "physician", "medical", "clinic", "gp", "huisarts", "arzt", "medecin"],
        "dentist": ["dentist", "dental", "teeth", "orthodont", "tandarts", "zahnarzt"],
        "real_estate": ["real estate", "realtor", "property", "broker", "makelaar", "immobilien", "inmobiliaria"],
        "tech": ["software", "tech", "developer", "engineer", "web design", "digital", "programmer", "app", "it services"],
        "consultant": ["consultant", "consulting", "advisory", "management", "berater"],
        "builder": ["builder", "construction", "contractor", "bauunternehmen", "aannemer"],
        "marketing": ["marketing", "seo", "advertising", "media", "agency", "reclame"],
        "restaurant": ["restaurant", "cafe", "diner", "bistro", "food"],
        "forex": ["forex", "fx trading", "currency trader", "prop firm", "prop trading", "day trader"]
    }

    matched_synonyms: List[str] = [niche]

    for cat_key, triggers in category_map.items():
        if any(trig in niche_lower for trig in triggers):
            syn_list = cfg.get("synonyms", {}).get(cat_key, [])
            matched_synonyms.extend(syn_list)
            break

    # Always ensure the original keyword is included first
    return list(dict.fromkeys([s.strip() for s in matched_synonyms if s.strip()]))


def get_market_code(country_code: str) -> str:
    """
    Returns the standardized Bing/Search market code (e.g. en-NZ, en-US, en-GB, de-DE)
    for exact localized search engine geotargeting.
    """
    c = (country_code or "US").upper()
    market_map = {
        "US": "en-US", "GB": "en-GB", "NZ": "en-NZ", "CA": "en-CA",
        "AU": "en-AU", "DE": "de-DE", "FR": "fr-FR", "ES": "es-ES",
        "IT": "it-IT", "NL": "nl-NL", "MX": "es-MX", "IN": "en-IN",
        "JP": "ja-JP", "BR": "pt-BR", "ZA": "en-ZA", "IE": "en-IE",
        "SG": "en-SG", "CH": "de-CH", "AT": "de-AT", "SE": "sv-SE",
        "NO": "nb-NO", "DK": "da-DK", "FI": "fi-FI", "PL": "pl-PL",
        "BE": "fr-BE", "PT": "pt-PT", "AR": "es-AR", "CL": "es-CL",
        "CO": "es-CO", "AE": "en-AE", "SA": "ar-SA"
    }
    return market_map.get(c, "en-US")
