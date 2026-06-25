# SAMS Testing Strategy Guide

This document details the testing architecture, methodology, and best practices for the Smart Asset Management System (SAMS).

---

## 1. Testing Philosophy & Levels

SAMS utilizes a dual-layered testing strategy designed to achieve high test coverage, rapid feedback, and database-level consistency:

```mermaid
graph TD
    A[SAMS Test Suite] --> B[Unit Tests]
    A --> C[Integration Tests]
    
    B --> B1[Service Layer Functions]
    B --> B2[Selector Queries]
    B --> B3[Model Fields & Properties]
    
    C --> C1[Multi-App End-to-End Workflows]
    C --> C2[View-to-Database Transitions]
    C --> C3[Authentication & Permissions]
```

### A. Unit Testing Strategy
Unit tests focus on the isolated testing of single components. In SAMS, since business logic is decoupled from views, we test:
1. **Services (Write Operations)**: Verify inputs, validation rules, return types, database records created, and side-effects (e.g., triggering audit logs or notifications).
2. **Selectors (Read Operations)**: Verify queries, aggregations, searching, and filtering. Ensure complex queries return the expected dataset.
3. **Models**: Verify model constraints, default fields, string representations (`__str__`), and calculated properties (e.g., asset depreciation, utilization scores).

### B. Integration Testing Strategy
Integration tests verify how multiple apps, layers, and services coordinate:
1. **End-to-End Asset Workflows**: Test the full lifecycle of an asset:
   `User Creation` ➔ `Organization Setup` ➔ `Asset Onboarding` ➔ `Asset Assignment` ➔ `Maintenance Tickets` ➔ `Audit Log Verification`
2. **Web Layer & Views**: Verify HTTP responses, redirection behavior, form validation errors, context processors, and authentication decorators.
3. **Database State & Transactions**: Ensure database constraints (like foreign key protections, unique serial numbers) operate correctly.

---

## 2. Test Architecture & Pytest Configuration

SAMS uses `pytest` and `pytest-django` for executing tests.

### Config Files
- **`pytest.ini`**: Configures Django settings for testing (`config.settings.local`) and defines pytest parameters.
- **`conftest.py`**: Declares shared fixtures (e.g., seeding core roles, organizations, and testing clients).

### Key Test Decorators & Markers
- **Database Access**: Mark tests requiring database access with `@pytest.mark.django_db`.
- **Fixtures**: Use standard injectables such as:
  - `client`: Django's test client to make HTTP requests.
  - `seeded_roles`: Fixture that seeds system-wide security roles (`SUPER_ADMIN`, `ORG_ADMIN`, `EMPLOYEE`, etc.).

---

## 3. Writing Test Cases: Best Practices & Patterns

### A. Service Layer Tests
Always mock external side effects or time-dependent inputs, and verify changes to the database.
```python
@pytest.mark.django_db
def test_successful_asset_assignment(seeded_roles):
    admin = create_user(email="admin@example.com", role_code="ORG_ADMIN")
    asset = create_asset(category_id=cat.id, asset_name="Test Laptop")
    emp = create_employee(employee_id="EMP123", email="emp@example.com")
    
    # Execute Service
    assignment = assign_asset(
        asset_id=str(asset.id),
        employee_id=emp.id,
        assigned_by_user=admin,
        assigned_date=date.today()
    )
    
    # Assertions
    assert assignment.status == "active"
    asset.refresh_from_db()
    assert asset.status == "Assigned"
```

### B. Selector Layer Tests
Populate dummy records and verify that filters, limits, and aggregations return correct results.
```python
@pytest.mark.django_db
def test_asset_selectors_filtering():
    # Setup
    cat1 = Category.objects.create(name="Laptops")
    cat2 = Category.objects.create(name="Monitors")
    create_asset(category_id=cat1.id, asset_name="MacBook")
    create_asset(category_id=cat2.id, asset_name="Dell Monitor")
    
    # Execute Selector
    laptops = get_assets(category_id=cat1.id)
    
    # Assert
    assert laptops.count() == 1
    assert laptops.first().asset_name == "MacBook"
```

### C. View & Form Tests
Verify redirects, authorization enforcement, and contextual elements.
```python
@pytest.mark.django_db
def test_asset_create_view_requires_auth(client):
    response = client.get("/assets/create/")
    assert response.status_code == 302  # Redirects to login
```

---

## 4. Execution Commands

### Run All Tests
```powershell
.venv\Scripts\python.exe -m pytest -v
```

### Run Tests in a Specific App
```powershell
.venv\Scripts\python.exe -m pytest apps/assets/tests.py -v
```

### Run a Single Test Case
```powershell
.venv\Scripts\python.exe -m pytest apps/assets/tests.py::test_asset_services -v
```

### Run Coverage Report
```powershell
.venv\Scripts\python.exe -m pytest --cov=apps -v
```
