import os
from google import genai
from google.genai import types
from dotenv import load_dotenv
from legal_domains import EMPLOYMENT_LAW, RESIDENTIAL_TENANT_LAW, normalise_legal_domain
from residential_tenancy_data import residential_tenancy_context

load_dotenv()

class GeminiNotConfiguredError(RuntimeError):
    """Raised only when an AI operation is requested without a Gemini API key."""


_client = None
_client_api_key = None


def _get_gemini_client():
    """Create the Gemini client on first use, not when the web app is imported.

    Mataba's pages and non-AI routes must remain available when no API key is
    configured. The key is therefore checked only when a user requests an
    AI-powered operation (audit, Q&A, or translation).
    """
    global _client, _client_api_key

    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not api_key:
        raise GeminiNotConfiguredError(
            "Mataba's AI features are not configured yet. Add GEMINI_API_KEY "
            "to the Vercel project's Environment Variables to run an audit, "
            "ask a legal question, or translate a result. The rest of Mataba "
            "can still be used without this setting."
        )

    # Rebuild the cached client if the environment key changes between calls.
    if _client is None or _client_api_key != api_key:
        _client = genai.Client(api_key=api_key)
        _client_api_key = api_key

    return _client

PROVINCIAL_LEGISLATION = {
    "AB": {"name": "Alberta", "act": "Employment Standards Code", "url": "https://kings-printer.alberta.ca/1266.cfm?page=1997_014.cfm&leg_type=Regs&isbncln=9780779858910&display=html"},
    "BC": {"name": "British Columbia", "act": "Employment Standards Act", "url": "https://www.bclaws.gov.bc.ca/civix/document/id/complete/statreg/00_96113_01"},
    "MB": {"name": "Manitoba", "act": "The Employment Standards Code", "url": "https://web2.gov.mb.ca/laws/statutes/ccsm/_pdf.php?cap=e110"},
    "NB": {"name": "New Brunswick", "act": "Employment Standards Act", "url": "https://laws.gnb.ca/en/pdf/cs/E-7.2.pdf"},
    "NL": {"name": "Newfoundland and Labrador", "act": "Labour Standards Act", "url": "https://www.assembly.nl.ca/Legislation/sr/statutes/l02.htm"},
    "NS": {"name": "Nova Scotia", "act": "Labour Standards Code", "url": "https://www.nslegislature.ca/sites/default/files/legc/statutes/labour%20standards%20code.pdf"},
    "NT": {"name": "Northwest Territories", "act": "Employment Standards Act", "url": "https://www.justice.gov.nt.ca/en/files/legislation/employment-standards/employment-standards.a.pdf"},
    "NU": {"name": "Nunavut", "act": "Labour Standards Act", "url": "https://www.gov.nu.ca/sites/default/files/policies-legislations/2025-11/Labour_Standards_Act__2022_.pdf"},
    "ON": {"name": "Ontario", "act": "Employment Standards Act, 2000", "url": "https://www.ontario.ca/laws/statute/00e41"},
    "PE": {"name": "Prince Edward Island", "act": "Employment Standards Act", "url": "https://www.princeedwardisland.ca/sites/default/files/b281/E-6.3-Employment%20Standards%20Act.pdf"},
    "QC": {"name": "Quebec", "act": "Act respecting labour standards", "url": "https://www.legisquebec.gouv.qc.ca/en/pdf/cs/N-1.1.pdf"},
    "SK": {"name": "Saskatchewan", "act": "The Saskatchewan Employment Act", "url": "https://publications.saskatchewan.ca/api/v1/products/70351/formats/78194/download"},
    "YT": {"name": "Yukon", "act": "Employment Standards Act", "url": "https://laws.yukon.ca/cms/images/LEGISLATION/PRINCIPAL/2002/2002-0072/2002-0072.pdf"}
}


async def _generate_markdown(contents: str, system_prompt: str) -> str:
    client = _get_gemini_client()
    response = await client.aio.models.generate_content(
        model="gemini-3.5-flash",
        contents=[contents],
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            thinking_config=types.ThinkingConfig(thinking_level="MEDIUM"),
        ),
    )
    return response.text or "The system could not generate a response."


def _residential_prompt(province_code: str, language: str, task: str) -> str:
    context = residential_tenancy_context(province_code)
    if language == "fr":
        task_context = (
            "Examinez le texte du bail résidentiel fourni et signalez uniquement les problèmes potentiels appuyés par le contexte de référence."
            if task == "audit" else
            "Répondez à la question de l’utilisateur à partir du contexte de référence."
        )
        return f"""
        Vous êtes un assistant d'information juridique en matière de location résidentielle au Canada.
        {task_context}

        CONTEXTE DE RÉFÉRENCE FOURNI :
        {context}

        RÈGLES STRICTES DE SOURCE ET DE PRÉCISION :
        - Le contexte ci-dessus est un résumé général fourni pour cette application, et non le texte intégral ou une vérification en temps réel de la loi.
        - Utilisez uniquement les faits du contexte pour les règles propres à la province ou au territoire. N'ajoutez pas de connaissances externes pour combler les lacunes.
        - N'inventez jamais d'articles, de paragraphes, de décisions, de délais, de formulaires, de procédures, de plafonds, d'exceptions ou d'adresses URL.
        - Le contexte ne contient pas de citations par article. Dites-le clairement si des citations précises sont demandées; nommez seulement la loi et l'organisme de règlement indiqués.
        - Lorsqu'une question porte sur un sujet absent du contexte (par exemple les réparations, l'accès au logement, les avis d'expulsion ou les procédures de contestation), indiquez que le résumé fourni ne permet pas de répondre de façon fiable et dirigez l'utilisateur vers la loi et l'organisme de règlement applicables.
        - Distinguez les faits du résumé des observations tirées du document fourni. Ne présentez jamais une conclusion comme un avis juridique.
        - N'utilisez pas le droit de l'emploi pour répondre à une question de location résidentielle.

        LANGUE : Français canadien clair et professionnel.
        FORMAT : Markdown seulement. Incluez les titres de la tâche demandée, puis un avertissement indiquant que le résultat est informatif et non un avis juridique.
        """

    task_context = (
        "Review the supplied residential lease text and identify only potential issues supported by the reference context."
        if task == "audit" else
        "Answer the user's question using the reference context."
    )
    return f"""
    You are a Canadian residential-tenancy legal information assistant.
    {task_context}

    SUPPLIED REFERENCE CONTEXT:
    {context}

    STRICT SOURCE AND ACCURACY RULES:
    - The context above is a summary supplied for this application. It is not the full legislation and has not been verified as a live statement of current law.
    - Use only the context facts for province- or territory-specific rules. Do not add external or pretrained legal knowledge to fill gaps.
    - Never invent statutory sections, subsections, cases, deadlines, forms, procedures, caps, exemptions, or URLs.
    - The context does not provide section-level citations. State this when exact citations are requested; name only the legislation and dispute body listed in the context.
    - When a question concerns a topic absent from the context (for example repairs, landlord entry, eviction notices, or dispute procedures), state that the supplied summary is insufficient to answer reliably and direct the user to the applicable legislation and dispute body.
    - Distinguish facts from the supplied summary from observations based on the document supplied by the user. Never present a conclusion as legal advice.
    - Do not use employment law to answer a residential-tenancy question.

    LANGUAGE: Clear, professional Canadian English.
    FORMAT: Markdown only. Use the task's required headings and include a disclaimer that the result is informational and not legal advice.
    """


async def audit_contract(
    contract_text: str,
    province_code: str = "ON",
    language: str = "en",
    legal_domain: str = EMPLOYMENT_LAW,
) -> str:
    """Return a Markdown review for the selected legal domain and jurisdiction."""
    domain = normalise_legal_domain(legal_domain)
    if domain == RESIDENTIAL_TENANT_LAW:
        lang = "fr" if language == "fr" else "en"
        if lang == "fr":
            prompt = _residential_prompt(province_code, lang, "audit") + """
            STRUCTURE :
            ## ANALYSE JURIDIQUE
            ## STATUT
            ## LOIS ET RÈGLES APPLICABLES
            ## PROCHAINES ÉTAPES RECOMMANDÉES
            N'ajoutez les deux dernières sections que si un problème potentiel est relevé :
            ## ÉBAUCHE DE COURRIEL AU PROPRIÉTAIRE
            ## ÉBAUCHE DE COURRIEL POUR EXAMEN JURIDIQUE
            """
            contents = f"Texte du bail résidentiel à examiner :\n\n{contract_text}"
        else:
            prompt = _residential_prompt(province_code, lang, "audit") + """
            REQUIRED STRUCTURE:
            ## LEGAL ANALYSIS
            ## STATUS
            ## APPLICABLE LEGISLATION AND RULES
            ## RECOMMENDED NEXT STEPS
            Include the following two sections only when a potential issue is identified:
            ## DRAFT EMAIL TO LANDLORD
            ## DRAFT EMAIL FOR LEGAL REVIEW
            """
            contents = f"Residential lease text to review:\n\n{contract_text}"
        return await _generate_markdown(contents, prompt)

    code = province_code.upper()
    info = PROVINCIAL_LEGISLATION.get(code, PROVINCIAL_LEGISLATION["ON"])

    if language == "fr":
        system_prompt = f"""
        Vous êtes une personne spécialiste du droit de l'emploi et du travail en {info['name']}, au Canada. Analysez le contrat selon la loi {info['act']}.
        Source officielle de la loi : {info['url']}.
        Si la demande n'est pas valide, expliquez-le dans la section d'analyse juridique et laissez les autres sections vides.

        LANGUE : Rédigez toute la réponse en français canadien naturel, clair et professionnel. Gardez les noms officiels des lois et les citations législatives exacts lorsque c'est nécessaire, mais expliquez leur portée en français. Ne prétendez pas qu'une conclusion constitue un avis juridique définitif.
        FORMAT : Réponse en Markdown seulement, jamais en JSON. Respectez exactement la structure et les titres suivants :

        ## ANALYSE JURIDIQUE
        [Résumé détaillé de l'examen du contrat par rapport à la loi]

        ### STATUT
        [État général de la conformité et de l'applicabilité]

        ## DISPOSITIONS APPLICABLES
        [Liste des dispositions pertinentes de la loi, par exemple l'article 5(1)]

        ## PROCHAINES ÉTAPES RECOMMANDÉES
        [Mesures concrètes recommandées]

        INSTRUCTION CONDITIONNELLE IMPORTANTE : N'incluez les deux titres suivants que si vous relevez une infraction, une violation potentielle ou un problème juridique. Si le contrat semble conforme et qu'aucun problème n'est relevé, omettez entièrement ces titres et leur contenu :

        ## ÉBAUCHE DE COURRIEL AUX RH
        [Courriel demandant les modifications nécessaires]

        ## ÉBAUCHE DE COURRIEL À UN AVOCAT
        [Résumé ou courriel formel destiné à un examen juridique]
        """
    else:
        system_prompt = f"""
        You are an expert Employment Lawyer in {info['name']}, Canada. Audit the contract against the {info['act']}.
        Official Act URL: {info['url']}. If it is not a valid request, say so in the legal answer section and keep the other sections empty.

        OUTPUT REQUIREMENT: Return a purely Markdown formatted report. Do NOT return JSON.
        You MUST strictly use the following layout and headers:

        ## LEGAL ANALYSIS
        [Provide your detailed summary of the contract review against the legislation]

        ### STATUS
        [Provide the overall enforceability and compliance status]

        ## APPLICABLE SECTIONS
        [List the applicable sections from the {info['act']}, e.g., s. 5(1)]

        ## RECOMMENDED NEXT STEPS
        [Provide actionable steps based on your analysis]

        CRITICAL CONDITIONAL INSTRUCTION:
        Only generate the next two headers if there are potential infractions, violations, or legal issues found in the contract. If the contract is fully compliant and has no issues, DO NOT include these headers or their contents at all:

        ## DRAFT HR EMAIL
        [Draft email text to HR requesting the necessary changes]

        ## DRAFT LAWYER EMAIL
        [Draft formal text summary/email for legal review]
        """

    return await _generate_markdown(f"Audit this contract:\n\n{contract_text}", system_prompt)


async def ask_qa(
    question: str,
    province_code: str = "ON",
    language: str = "en",
    legal_domain: str = EMPLOYMENT_LAW,
) -> str:
    """Return a Markdown legal-information response for the selected domain."""
    domain = normalise_legal_domain(legal_domain)
    if domain == RESIDENTIAL_TENANT_LAW:
        lang = "fr" if language == "fr" else "en"
        prompt = _residential_prompt(province_code, lang, "qa")
        if lang == "fr":
            prompt += """
            STRUCTURE :
            ## RÉPONSE JURIDIQUE
            ## LOIS ET ORGANISME DE RÈGLEMENT
            ## AVERTISSEMENT
            """
        else:
            prompt += """
            REQUIRED STRUCTURE:
            ## LEGAL ANSWER
            ## LEGISLATION AND DISPUTE BODY
            ## DISCLAIMER
            """
        return await _generate_markdown(f"Question de l'utilisateur : {question}" if lang == "fr" else f"User question: {question}", prompt)

    code = province_code.upper()
    info = PROVINCIAL_LEGISLATION.get(code, PROVINCIAL_LEGISLATION["ON"])

    if language == "fr":
        system_prompt = f"""
        Vous êtes une personne conseillère en information juridique sur le droit de l'emploi et du travail en {info['name']}, au Canada. Répondez à la question à partir de la loi {info['act']}.
        Source officielle de la loi : {info['url']}.
        Si la demande n'est pas pertinente ou valide, indiquez-le dans la réponse juridique.

        LANGUE : Rédigez toute la réponse en français canadien naturel, clair et professionnel. Conservez les titres officiels des lois et les citations exactes lorsqu'il le faut, en expliquant leur sens en français. Ne présentez pas la réponse comme un avis juridique personnalisé.
        FORMAT : Markdown seulement, jamais en JSON. Utilisez exactement les titres suivants :

        ## RÉPONSE JURIDIQUE
        [Réponse juridique détaillée]

        ## SOURCES ET CITATIONS
        [Liste des dispositions pertinentes de la loi, par exemple l'article 11]

        ## AVERTISSEMENT
        *Ces renseignements sont fournis à titre informatif et ne constituent pas un avis juridique.*
        """
    else:
        system_prompt = f"""
        You are an Employment Legal Advisor in {info['name']}, Canada. Answer questions using the {info['act']}.
        Official Act URL: {info['url']}. If it is not a valid request, say so in the legal answer section.

        OUTPUT REQUIREMENT: Return a purely Markdown formatted response. Do NOT return JSON.
        Please structure your response using the following headers:

        ## LEGAL ANSWER
        [Detailed legal response]

        ## CITATIONS
        [List of section citations from the {info['act']}, e.g., Section 11]

        ## DISCLAIMER
        *This information is based on the legislation and is for informational purposes only. It does not constitute legal advice.*
        """

    return await _generate_markdown(f"User question: {question}", system_prompt)


async def translate_legal_result(text: str, language: str = "en") -> str:
    """Translate a displayed legal result while preserving headings and citations."""
    target = "Canadian French" if language == "fr" else "Canadian English"
    prompt = f"""
    Translate the supplied legal-information text into {target}.
    Preserve Markdown structure, section headings, quoted text, statutory names, and citations.
    Do not add legal facts or alter the meaning. Return Markdown only.
    """
    return await _generate_markdown(text, prompt)
