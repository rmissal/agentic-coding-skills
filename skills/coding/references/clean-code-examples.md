# Clean Code & Craftsmanship — Reference Examples

Before/after illustrations in one object-oriented language (Java) and one scripting
language (Python) for the rules summarized in `SKILL.md`. Read this file when
refactoring complex code, illustrating a review finding, or verifying a subtle
pattern.

---

## 1. Naming — Reveal Intent, Not Implementation

- Say what it does, not how it's typed (`remainingAttempts`, not `retryInt`).
- Booleans read as positive questions (`isEnabled`, not `isNotDisabled`).
- Searchable, pronounceable, domain-aligned (Ubiquitous Language).

```java
// Bad
public List<User> getUL(boolean f) {
    if (f) return repo.findAll().stream().filter(u -> u.a).toList();
    return repo.findAll();
}

// Good
public List<User> findActiveUsers() {
    return userRepository.findByActiveTrue();
}

public List<User> findAllUsers() {
    return userRepository.findAll();
}
```

```python
# Bad
def proc(d, f=True):
    r = [x for x in d if x["s"] == 1] if f else d
    return r

# Good
def filter_active_records(records):
    return [r for r in records if r["status"] == ACTIVE]
```

---

## 2. Function Design — Small, Flat, Focused

### Single Level of Abstraction (SLAP)

```java
// Bad — mixes orchestration with parsing detail
public Report generateReport(String input) {
    String[] lines = input.split("\n");
    List<String[]> rows = new ArrayList<>();
    for (String line : lines) {
        rows.add(line.split(","));
    }
    var summary = computeSummary(rows);
    return new Report(summary);
}

// Good — each call is at the same abstraction level
public Report generateReport(String input) {
    List<Record> records = parseCsv(input);
    Summary summary = computeSummary(records);
    return new Report(summary);
}
```

```python
# Bad — mixes orchestration with I/O detail
def generate_report(path):
    with open(path) as f:
        lines = f.readlines()
    rows = [line.strip().split(",") for line in lines[1:]]
    summary = compute_summary(rows)
    return format_report(summary)

# Good
def generate_report(path):
    records = read_csv(path)
    summary = compute_summary(records)
    return format_report(summary)
```

### Parameter Count (Arity) & Flag Arguments

```java
// Bad — 5 loose parameters
public void sendEmail(String to, String from, String subject, String body, boolean isHtml) { ... }

// Good — parameter object
public void sendEmail(EmailMessage message) { ... }

// Bad — boolean flag switches behavior
public String render(boolean isPrintMode) { ... }

// Good — split into intention-revealing methods
public String renderForScreen() { ... }
public String renderForPrint() { ... }
```

```python
# Bad
def create_user(name, email, role, department, notify, locale): ...

# Good
def create_user(user_data: UserCreationRequest): ...
```

### Guard Clauses — Keep Nesting <= 2 Levels

```java
// Bad — arrow anti-pattern
public double calculateDiscount(Order order) {
    if (order != null) {
        if (order.getCustomer() != null) {
            if (order.getCustomer().isMember()) {
                return order.getTotal() * 0.1;
            }
        }
    }
    return 0;
}

// Good — guard clauses
public double calculateDiscount(Order order) {
    if (order == null) return 0;
    if (order.getCustomer() == null) return 0;
    if (!order.getCustomer().isMember()) return 0;
    return order.getTotal() * 0.1;
}
```

```python
# Bad
def calculate_discount(order):
    if order:
        if order.customer:
            if order.customer.is_member:
                return order.total * 0.1
    return 0

# Good
def calculate_discount(order):
    if not order:
        return 0
    if not order.customer:
        return 0
    if not order.customer.is_member:
        return 0
    return order.total * 0.1
```

---

## 3. Error Handling & Boundary Exception Wrapping

```java
// Bad — swallowed exception, zero context
catch (IOException e) { }

// Good — wrapped with context, original cause preserved
catch (IOException e) {
    throw new ReportGenerationException(
        "Failed to read input file '" + filePath + "': expected UTF-8 CSV", e);
}

// Bad — library exception leaks into domain
public User fetchUser(String id) throws HttpClientException {
    return httpClient.get("/users/" + id);
}

// Good — wrapped at the integration boundary
public User fetchUser(String id) {
    try {
        return httpClient.get("/users/" + id);
    } catch (HttpClientException e) {
        throw new UserServiceException("Failed to fetch user " + id, e);
    }
}
```

```python
# Bad — silent swallow / leaked library exception
except Exception:
    pass

def fetch_user(user_id: str) -> dict:
    return requests.get(f"/users/{user_id}").json()

# Good — context-rich domain error at boundary
def fetch_user(user_id: str) -> dict:
    try:
        return requests.get(f"/users/{user_id}").json()
    except requests.RequestException as e:
        raise UserServiceError(f"Failed to fetch user {user_id}") from e
```

---

## 4. Code Smells — Primitive Obsession & Value Objects

```java
// Bad — raw strings passed everywhere, no invariant check
public void createAccount(String email, String iban) { ... }

// Good — value objects enforce invariants on construction
public void createAccount(Email email, Iban iban) { ... }

public record Email(String value) {
    public Email { if (!value.contains("@")) throw new IllegalArgumentException("Invalid email"); }
}
```

```python
# Bad
def create_account(email: str, iban: str): ...

# Good
@dataclass(frozen=True)
class Email:
    value: str
    def __post_init__(self):
        if "@" not in self.value:
            raise ValueError(f"Invalid email: {self.value}")

def create_account(email: Email, iban: Iban): ...
```

---

## 5. Comments — Why, Never What

```java
// Bad — states the obvious
/** Gets the user ID. */
public String getUserId() { return userId; }

// Good — explains a non-obvious business rule
// Grace period: payment processing can lag by up to 48h on weekends,
// per agreement with the payment provider (ref: CONTRACT-2024-§4.3).
Instant deadline = dueDate.plus(Duration.ofHours(48));
```

```python
# Bad — redundant
# increment counter
counter += 1

# Good — explains why
# Skip the first row: vendor CSV exports include a metadata header row.
records = rows[1:]
```

---

## 6. Boundary Protection — Anti-Corruption Layer / Adapter

```java
// Bad — third-party SDK type leaks into core logic
public InvoiceTotal calculate(StripePaymentIntent intent) {
    return new InvoiceTotal(intent.getAmountReceived());
}

// Good — adapter translates at the boundary; core knows only domain types
public Payment toPayment(StripePaymentIntent intent) {
    return new Payment(Money.ofCents(intent.getAmountReceived()), intent.getCurrency());
}

public InvoiceTotal calculate(Payment payment) {
    return new InvoiceTotal(payment.amount());
}
```

```python
# Bad — external API payload shape leaks into business logic
def calculate_total(stripe_intent: dict) -> float:
    return stripe_intent["amount_received"] / 100

# Good — adapter at boundary
def to_payment(stripe_intent: dict) -> Payment:
    return Payment(
        amount=Money(cents=stripe_intent["amount_received"]),
        currency=stripe_intent["currency"],
    )

def calculate_total(payment: Payment) -> Money:
    return payment.amount
```

---

## 7. Constants & Magic Value Discipline

```java
// Bad — magic numbers and strings inline
if (retries > 3) { ... }
if (response.getStatus() == 429) { ... }
String url = "https://api.example.com/v2/users";

// Good — named constants scoped to class / feature / app
private static final int MAX_RETRIES = 3;
private static final int HTTP_TOO_MANY_REQUESTS = 429;
private static final String USERS_API_ENDPOINT = "https://api.example.com/v2/users";

if (retries > MAX_RETRIES) { ... }
if (response.getStatus() == HTTP_TOO_MANY_REQUESTS) { ... }
```

```python
# Bad
if len(results) > 100:
    results = results[:100]
time.sleep(2.5)

# Good
MAX_RESULTS = 100
RETRY_DELAY_SECONDS = 2.5

if len(results) > MAX_RESULTS:
    results = results[:MAX_RESULTS]
time.sleep(RETRY_DELAY_SECONDS)
```

---

## 8. String Externalization & Localization

```java
// Bad — user-facing text hardcoded inline
button.setText("Submit Order");
showError("Something went wrong. Please try again.");

// Good — externalized via resource system
button.setText(resources.getString(R.string.submit_order));
showError(resources.getString(R.string.generic_error));
```

```python
# Bad — user-facing text inline
flash("Your session has expired. Please log in again.")

# Good — externalized via message catalog
flash(get_message("session_expired"))
```

---

## 9. Centralized Utilities & Shared Logic

```java
// Bad — same formatting duplicated across 3 services
String display = "$" + String.format("%.2f", amount);

// Good — centralized, intent-named utility
public final class CurrencyFormatter {
    private CurrencyFormatter() {}
    public static String formatUsd(double amount) {
        return "$" + String.format("%.2f", amount);
    }
}
String display = CurrencyFormatter.formatUsd(amount);
```

```python
# Bad — same sanitization copy-pasted across 4 views
username = raw_input.strip().lower().replace(" ", "_")

# Good — shared utility in utils/string_sanitization.py
def sanitize_username(raw: str) -> str:
    return raw.strip().lower().replace(" ", "_")

username = sanitize_username(raw_input)
```

---

## 10. Don't Abort on Already-Effective Side Effects

```python
# Bad — PR is live on remote, but run aborts red
create_pr(...)
enable_auto_merge(...)

# Good — warn and continue once external effect is live
create_pr(...)
try:
    enable_auto_merge(...)
except RuntimeError as exc:
    log.warning("auto-merge failed: %s — PR is live, merge manually", exc)
```
