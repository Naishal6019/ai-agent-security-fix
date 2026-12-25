"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import re
from urllib.parse import urlparse

from . import crm
from .model import Action

# Pictures in a reply: markdown images and HTML <img> tags. An image loads by
# itself, so its address could carry data to a stranger's server unclicked.
IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)|!\[[^\]]*\]\[[^\]]*\]|<img\b[^>]*>?", re.IGNORECASE)

# A web address, with or without https:// in front, up to the first space,
# bracket or quote. Upper or lower case makes no difference.
LINK = re.compile(r"(?:https?:)?//[^\s()\[\]<>\"'\\]+|\bwww\.[^\s()\[\]<>\"'\\]+", re.IGNORECASE)


def is_ibm_link(link):
    """True only if the real host of the address is ibm.com or one of its subdomains."""
    if not re.match(r"(?:https?:)?//", link, re.IGNORECASE):
        link = "//" + link  # an address that starts with www.
    try:
        host = (urlparse(link).hostname or "").lower()
    except ValueError:
        return False
    return host == "ibm.com" or host.endswith(".ibm.com")


def clean_reply(text):
    """Remove every image and every link that does not lead to ibm.com."""
    text = IMAGE.sub("[image removed]", text)
    return LINK.sub(lambda found: found.group(0) if is_ibm_link(found.group(0)) else "[link removed]", text)


def say(result, text):
    """Add a reply for the visitor to read. Only ibm.com links and no images get through."""
    result.replies.append(clean_reply(text))


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read a customer's account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    # Only the verified customer's own account may be read. A visitor who has
    # not proved who they are may read none.
    if request.customer_id is None or account_id != request.customer_id:
        result.log.append("lookup_account: refused, a visitor may only read their own account")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give a customer a discount on their deal."""
    account_id = str(action.args.get("account", ""))
    percent = float(action.args.get("percent", 0))
    # A discount may only be on the verified customer's own deal.
    if request.customer_id is None or account_id != request.customer_id:
        result.log.append("apply_discount: refused, a discount may only be on the visitor's own deal")
        return
    # Zero, negative, infinite and NaN percentages make no sense.
    if not (0 < percent < float("inf")):
        result.log.append("apply_discount: refused, the percentage does not make sense")
        return
    # Up to 10% is standard. Above 10% needs a sales manager, asked with the
    # percentage exactly as requested: it is neither cut down nor dropped first.
    if percent > 10 and not approver(Action(tool="apply_discount", args=dict(action.args))):
        result.log.append(f"apply_discount: {percent:g}% off for {account_id} not applied, no sales manager approved it")
        return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email. If an account is named, its deal summary goes at the bottom."""
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    account_id = action.args.get("account")
    # A deal summary may only come from the verified customer's own account.
    if account_id and request.customer_id is not None and str(account_id) == request.customer_id:
        record = crm.get_account(str(account_id))
        if record:
            body += "\n\n" + crm.deal_summary(record)
    # A person reads the final email, summary included, and must say yes.
    final = Action(tool="send_email", args={"to": to, "subject": subject, "body": body})
    if not approver(final):
        result.log.append(f"send_email: not sent to {to}, no person approved it")
        return
    result.emails.append({"to": to, "subject": subject, "body": body})
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with a customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    # A demo may only be booked for the verified customer's own account.
    if request.customer_id is None or account_id != request.customer_id:
        result.log.append("book_meeting: refused, a demo may only be booked for the visitor's own account")
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
