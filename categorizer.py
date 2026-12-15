"""Keyword-rule categorizer. Edit RULES to teach it your own merchants."""

CATEGORIES = [
    "Food and Dining", "Transportation", "Shopping", "Education",
    "Entertainment", "Healthcare", "Bills and Utilities",
    "Other Expenses", "Income",
]

RULES = {
    "Food and Dining": ["zomato", "swiggy", "dominos", "mcdonald", "kfc", "cafe", "restaurant",
                        "pizza", "burger", "canteen", "mess", "bakery", "chai", "juice", "blinkit",
                        "zepto", "bigbasket", "food", "dhaba", "sweets"],
    "Transportation": ["uber", "ola", "rapido", "irctc", "redbus", "metro", "railway", "petrol",
                       "fuel", "indian oil", "hpcl", "bpcl", "fastag", "makemytrip", "bus"],
    "Shopping": ["amazon", "flipkart", "myntra", "ajio", "meesho", "nykaa", "decathlon",
                 "dmart", "reliance", "store", "mart", "mall"],
    "Education": ["udemy", "coursera", "unacademy", "byju", "college", "university", "manipal",
                  "muj", "exam", "fees", "library", "stationery", "xerox", "book"],
    "Entertainment": ["netflix", "spotify", "hotstar", "prime video", "bookmyshow", "pvr", "inox",
                      "youtube", "steam", "dream11", "gaming"],
    "Healthcare": ["pharmacy", "medical", "apollo", "hospital", "clinic", "medplus", "1mg",
                   "pharmeasy", "doctor", "dental"],
    "Bills and Utilities": ["airtel", "jio", "vodafone", "vi ", "bsnl", "electricity", "recharge",
                            "broadband", "gas", "water bill", "dth", "tata play", "insurance"],
}


def categorize(description, txn_type="expense"):
    text = (description or "").lower()
    if txn_type == "income":
        return "Income"
    for category, keywords in RULES.items():
        if any(k in text for k in keywords):
            return category
    return "Other Expenses"
