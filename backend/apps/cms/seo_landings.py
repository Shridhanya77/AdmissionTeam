"""Curated SEO landing pages.

Only combinations with a clear search intent are created. State and board
pages are skipped when that record is not in the database, so the site does
not publish empty filter URLs.
"""

LANDINGS = [
    {
        "key": "/best-boarding-schools-in-india/",
        "listing_type": "BOARDING_SCHOOL",
        "heading": "Best boarding schools in India",
        "intro": "Compare boarding schools across India by board, classes, gender, and the fee details each school has published.",
        "read_more": (
            "A boarding school search in India usually starts with the state, the education board, and the age group a family needs. "
            "AdmissionTeam lists boarding schools that have published their profile, so the directory reflects schools currently available to browse rather than an unverified ranking. "
            "Use the filters to narrow CBSE, ICSE, and other boards, then open a profile for classes, facilities, and contact details. "
            "Fees and admission rules change by academic year, so confirm the latest information with the school before applying."
        ),
        "faqs": [
            ("How should I shortlist a boarding school in India?", "Start with the state and board, then compare published classes, gender, and fees on each school profile."),
            ("Does this page rank schools?", "No. It lists published boarding school profiles so families can compare the information schools have provided."),
        ],
    },
    {
        "key": "/top-boarding-schools-in-india/",
        "listing_type": "BOARDING_SCHOOL",
        "ordering": "-review_count",
        "heading": "Top boarding schools in India by published reviews",
        "intro": "Browse boarding schools that have published reviews, ordered by the number of reviews on their AdmissionTeam profiles.",
        "read_more": (
            "Review count is not a guarantee of academic quality. It shows which published boarding schools have more family feedback on AdmissionTeam. "
            "Read the review text, then check the school's board, location, and fee range. "
            "Schools with fewer reviews can still be a strong fit when the location and classes match what a family needs."
        ),
        "faqs": [
            ("Why are some well-known schools missing?", "A school appears here when its profile is published. Schools without a published profile are not included."),
            ("Are reviews verified?", "Reviews shown on a profile are the feedback published for that school. Confirm details directly with the school."),
        ],
    },
    {
        "key": "/best-girls-boarding-schools-in-india/",
        "listing_type": "BOARDING_SCHOOL",
        "gender": "GIRLS",
        "heading": "Best girls boarding schools in India",
        "intro": "Explore girls' boarding schools whose published profiles list girls as the student community.",
        "read_more": (
            "Girls' boarding schools differ in board, class range, and the residential facilities they describe. "
            "This page filters the boarding directory to schools marked for girls. "
            "Compare hostels, academics, and location on the profile, and ask the school about current admission seats and safety arrangements."
        ),
        "faqs": [
            ("Are co-ed schools included?", "No. This page is limited to profiles whose gender setting is girls."),
            ("Can I filter by board as well?", "Yes. Use the board filter on the listing after the page opens."),
        ],
    },
    {
        "key": "/best-boys-boarding-schools-in-india/",
        "listing_type": "BOARDING_SCHOOL",
        "gender": "BOYS",
        "heading": "Best boys boarding schools in India",
        "intro": "Browse boys' boarding schools from the published directory, then narrow the list by state and board.",
        "read_more": (
            "Boys' boarding schools on this page are profiles that record boys as the student community. "
            "Look at the classes offered and whether the school follows CBSE, ICSE, or another board. "
            "Residential life, sports, and fees are described on each profile when the school has published them."
        ),
        "faqs": [
            ("Does this include day schools?", "No. The page stays inside the boarding school directory."),
            ("How do I see schools in one state?", "Choose a state in the filters. State landing pages are also linked from the directory."),
        ],
    },
    {
        "key": "/best-coed-boarding-schools-in-india/",
        "listing_type": "BOARDING_SCHOOL",
        "gender": "COED",
        "heading": "Best co-ed boarding schools in India",
        "intro": "Find co-educational boarding schools whose profiles are published for families comparing mixed residential campuses.",
        "read_more": (
            "Co-ed boarding schools educate girls and boys on the same campus, with arrangements that vary by school. "
            "This listing keeps only profiles marked co-ed. "
            "Review the board, location, and published fee band, then contact the school about hostel allocation and admission dates."
        ),
        "faqs": [
            ("What does co-ed mean here?", "The school profile records a co-educational student community."),
            ("Can fees be compared?", "Yes, where the school has published a fee amount for the selected academic year."),
        ],
    },
    {
        "key": "/best-boarding-schools-in-karnataka/",
        "listing_type": "BOARDING_SCHOOL",
        "state_slug": "karnataka",
        "heading": "Best boarding schools in Karnataka",
        "intro": "See boarding schools published in Karnataka, including Bengaluru and other cities in the state directory.",
        "read_more": (
            "Karnataka boarding schools serve families looking at Bengaluru as well as smaller campus towns. "
            "This page limits the directory to Karnataka when that state exists in AdmissionTeam's geography data. "
            "Compare CBSE and other boards, then open a city filter if you want a tighter location."
        ),
        "faqs": [
            ("Which cities in Karnataka are included?", "Every published boarding school linked to Karnataka. Use the city filter to narrow further."),
            ("Are day schools in Karnataka listed here?", "No. Open the day school directory for non-residential schools."),
        ],
    },
    {
        "key": "/best-boarding-schools-in-maharashtra/",
        "listing_type": "BOARDING_SCHOOL",
        "state_slug": "maharashtra",
        "heading": "Best boarding schools in Maharashtra",
        "intro": "Browse published boarding schools in Maharashtra, from Mumbai and Pune to other cities in the state.",
        "read_more": (
            "Maharashtra families often compare boarding schools by proximity to Mumbai or Pune and by the board the school follows. "
            "The listing uses the Maharashtra state record so results stay inside that state. "
            "Check each profile for classes and the latest published fees before planning a campus visit."
        ),
        "faqs": [
            ("Is Pune included?", "Yes, when a Pune school is published under Maharashtra. Filter by city to see only that city."),
            ("How current are the fees?", "Fees are the figures the school profile currently shows. Confirm them with the school."),
        ],
    },
    {
        "key": "/best-boarding-schools-in-tamil-nadu/",
        "listing_type": "BOARDING_SCHOOL",
        "state_slug": "tamil-nadu",
        "heading": "Best boarding schools in Tamil Nadu",
        "intro": "Explore boarding schools published for Tamil Nadu, including Chennai and other cities in the state.",
        "read_more": (
            "Tamil Nadu boarding options range from city campuses to schools in the hills and smaller towns. "
            "This page keeps the directory inside Tamil Nadu. "
            "Use the board and gender filters to match the curriculum and student community you need."
        ),
        "faqs": [
            ("Does this include schools in Chennai only?", "No. It includes published boarding schools across Tamil Nadu. Filter by city for Chennai alone."),
            ("Can I compare two schools?", "Yes. Add published profiles to the compare bar from the listing."),
        ],
    },
    {
        "key": "/best-cbse-boarding-schools-in-india/",
        "listing_type": "BOARDING_SCHOOL",
        "board_code": "CBSE",
        "heading": "Best CBSE boarding schools in India",
        "intro": "Look through boarding schools whose published profile is linked to the CBSE board.",
        "read_more": (
            "CBSE boarding schools follow the Central Board of Secondary Education curriculum described on their profiles. "
            "This landing page applies the CBSE board filter when that board exists in the database. "
            "Still confirm the affiliation year with the school, because board status can change."
        ),
        "faqs": [
            ("Are ICSE schools mixed in?", "No. The board filter is limited to CBSE."),
            ("Can I add a state filter?", "Yes. Choose a state on the listing without leaving this page."),
        ],
    },
    {
        "key": "/best-icse-boarding-schools-in-india/",
        "listing_type": "BOARDING_SCHOOL",
        "board_code": "ICSE",
        "heading": "Best ICSE boarding schools in India",
        "intro": "Browse boarding schools published with an ICSE or CISCE board association.",
        "read_more": (
            "ICSE boarding schools are listed when their profile is tied to the ICSE board record. "
            "If your database uses the CISCE code instead, the seeder also accepts that code. "
            "Compare locations and published fees, then verify the council affiliation on the school site."
        ),
        "faqs": [
            ("What if a school offers both CBSE and ICSE?", "It appears on the board page that matches the board stored on its profile."),
            ("Is this a ranking?", "No. It is a filtered directory of published ICSE boarding profiles."),
        ],
    },
    {
        "key": "/best-engineering-colleges-in-india/",
        "listing_type": "ENGINEERING_COLLEGE",
        "heading": "Best engineering colleges in India",
        "intro": "Compare published engineering colleges by state, course, and the admission details each college has shared.",
        "read_more": (
            "Engineering college research should cover the branch, the state, and how admissions are described. "
            "This directory shows engineering colleges with a published AdmissionTeam profile. "
            "Open a college to review courses and fees, and use the state links to move into a local list."
        ),
        "faqs": [
            ("Are all AICTE colleges included?", "Only colleges with a published profile appear. Approval details are those the college has provided."),
            ("Can I search by course?", "Yes. Use the course filter or the course links below the results."),
        ],
    },
    {
        "key": "/best-engineering-colleges-in-karnataka/",
        "listing_type": "ENGINEERING_COLLEGE",
        "state_slug": "karnataka",
        "heading": "Best engineering colleges in Karnataka",
        "intro": "See engineering colleges published in Karnataka, including campuses around Bengaluru.",
        "read_more": (
            "Karnataka engineering searches often focus on Bengaluru and on branches such as computer science and electronics. "
            "This page restricts the engineering directory to Karnataka. "
            "Compare courses on the college profile and confirm entrance requirements with the college."
        ),
        "faqs": [
            ("Does this include management colleges?", "No. Management colleges have their own directory and landing pages."),
            ("How do I see one city?", "Apply the city filter after the Karnataka list loads."),
        ],
    },
    {
        "key": "/best-engineering-colleges-in-maharashtra/",
        "listing_type": "ENGINEERING_COLLEGE",
        "state_slug": "maharashtra",
        "heading": "Best engineering colleges in Maharashtra",
        "intro": "Browse engineering colleges published in Maharashtra, including Mumbai and Pune.",
        "read_more": (
            "Maharashtra has a large set of engineering campuses. This page keeps results inside the state record for Maharashtra. "
            "Use course and city filters to avoid scanning the full state list. "
            "Fee figures are the ones published on each college profile."
        ),
        "faqs": [
            ("Are polytechnics included?", "Only institutions published in the engineering college directory."),
            ("Can I sort by reviews?", "Use the sort control on the listing where review data is available."),
        ],
    },
    {
        "key": "/best-management-colleges-in-india/",
        "listing_type": "MANAGEMENT_COLLEGE",
        "heading": "Best management colleges in India",
        "intro": "Explore published management colleges and compare programmes, locations, and fees.",
        "read_more": (
            "Management college listings cover institutions that have published a management profile, not every private campus in the country. "
            "Review the programmes and campus city, then open the profile for admissions information. "
            "For MBA-specific wording, use the MBA landing page, which filters by the MBA course label when colleges have tagged that course."
        ),
        "faqs": [
            ("Is this only for MBA?", "No. This page is the full management college directory. The MBA page applies a course filter."),
            ("How are colleges ordered?", "The default directory order is used unless you change the sort on the page."),
        ],
    },
    {
        "key": "/best-mba-colleges-in-india/",
        "listing_type": "MANAGEMENT_COLLEGE",
        "course": "MBA",
        "heading": "Best MBA colleges in India",
        "intro": "Find management colleges whose published profiles mention an MBA course.",
        "read_more": (
            "The MBA filter looks for colleges tagged with an MBA course in the directory. "
            "It will not invent colleges that have not published that course. "
            "Compare location and fees, and confirm entrance tests and specialisations with the college."
        ),
        "faqs": [
            ("Why is a well-known MBA college missing?", "It appears when its profile is published and the course tag matches MBA."),
            ("Can I limit this to one state?", "Yes. Add a state filter on the listing."),
        ],
    },
    {
        "key": "/best-management-colleges-in-karnataka/",
        "listing_type": "MANAGEMENT_COLLEGE",
        "state_slug": "karnataka",
        "heading": "Best management colleges in Karnataka",
        "intro": "Browse management colleges published in Karnataka, with Bengaluru among the cities you can filter.",
        "read_more": (
            "Karnataka management programmes include university departments and standalone colleges. "
            "This landing page keeps the management directory inside Karnataka. "
            "Use the course section under the results to move into a specific programme."
        ),
        "faqs": [
            ("Are engineering colleges included?", "No. Switch to the engineering directory for those profiles."),
            ("Can I search by college name?", "Yes. Use the search field on the listing."),
        ],
    },
]


def sync_seo_landings():
    from apps.geography.models import State
    from apps.schools.models import Board

    from .models import SEOSettings

    for spec in LANDINGS:
        state = None
        if spec.get("state_slug"):
            state = State.objects.filter(slug=spec["state_slug"]).select_related("country").first()
            if state is None:
                continue
        board = None
        if spec.get("board_code"):
            board = Board.objects.filter(board_code__iexact=spec["board_code"]).first()
            if board is None and spec["board_code"] == "ICSE":
                board = Board.objects.filter(board_code__iexact="CISCE").first()
            if board is None:
                continue
        faqs = [{"question": question, "answer": answer} for question, answer in spec["faqs"]]
        defaults = {
            "listing_type": spec["listing_type"],
            "heading": spec["heading"],
            "intro": spec["intro"],
            "read_more": spec["read_more"],
            "default_heading": spec["heading"],
            "default_intro": spec["intro"],
            "default_read_more": spec["read_more"],
            "title": spec["heading"],
            "description": spec["intro"][:500],
            "faqs": faqs,
            "gender": spec.get("gender", ""),
            "course": spec.get("course", ""),
            "listing_ordering": spec.get("ordering", ""),
            "is_active": True,
            "sitemap_include": True,
            "robots": "index,follow",
        }
        if state is not None:
            defaults["state"] = state
            defaults["country"] = state.country
        if board is not None:
            defaults["board"] = board
        SEOSettings.objects.get_or_create(key=spec["key"], defaults=defaults)
