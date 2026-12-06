# HBTU Book Marketplace

<p align="center">
  A Telegram-powered book marketplace built for the HBTU student community.
</p>

<p align="center">
  <strong>Discover · Buy · Sell · Reuse</strong>
</p>

<p align="center">
  <a href="https://books.omni-net.tech">Live Application</a> ·
  <a href="https://t.me/hbtubookbot">Telegram Bot</a> ·
  <a href="https://book-bot-96p.pages.dev">Frontend Deployment</a>
</p>

---

## Overview

**HBTU Book Marketplace** is a student-oriented marketplace designed to make buying and selling academic books easier within the university community.

The platform connects students who want to sell their previously used books with students who need affordable academic materials.

Instead of relying entirely on scattered group messages and informal transactions, students can discover book listings through a centralized Telegram Mini App experience.

The application combines a FastAPI backend, MongoDB database, and Telegram Bot integration to provide a lightweight marketplace accessible directly from Telegram.

### Why This Project?

Academic books are often expensive, while many students already own books they no longer need.

HBTU Book Marketplace aims to make those resources more accessible by providing a dedicated place where students can discover available books, manage their listings, and connect with potential buyers.

**Built around three principles:**

- **Accessibility:** Open the marketplace directly through Telegram.
- **Community:** Connect buyers and sellers within the HBTU student ecosystem.
- **Sustainability:** Give previously owned academic books another useful life.

---

## Key Features

### 1. Book Marketplace

Browse available academic book listings through a centralized marketplace.

- Discover books listed by other students.
- View available book information.
- Explore listings relevant to academic majors.
- Find books without searching through multiple chat groups.

### 2. Sell Books

Students can publish their own book listings and make previously owned books available to other students.

The marketplace is designed to simplify the process of connecting sellers with potential buyers.

### 3. My Books

A dedicated area for managing personal book listings.

- View your published listings.
- Edit supported listing information.
- Maintain your own book inventory.
- Manage book information without creating an entirely new listing.

### 4. Telegram Integration

The marketplace is accessible through its dedicated Telegram bot.

- Launch the Mini App directly from Telegram.
- Use Telegram as the primary entry point.
- Connect marketplace interactions with the bot.
- Receive buyer confirmation messages through Telegram.

### 5. Major-Based Discovery

The platform supports academic-major-based filtering to help students find relevant books.

Major filtering is particularly important in a university environment where different departments use different textbooks and academic materials.

### 6. Contact Administration

Users can access the administration contact option when assistance is needed.

The interface includes a dedicated Contact Admin interaction.

### 7. Buyer Notifications

The bot supports buyer-related confirmation messaging to help connect marketplace interactions with Telegram users.

---

## Screenshots & Preview

> Add actual application screenshots here to showcase the marketplace interface.

Recommended screenshots:

| Screenshot | Description |
|---|---|
| Home | Marketplace landing page |
| Discover | Book browsing and discovery |
| Book Details | Individual book information |
| My Books | Seller listing management |
| Edit Listing | Editing book information |
| Contact Admin | Administration contact interface |

---

## System Architecture

The application follows a client-server architecture with Telegram serving as the primary entry point.

```mermaid
flowchart TD
    U["Student / User"]
    T["Telegram"]
    M["Telegram Mini App"]
    F["Frontend Application"]
    B["FastAPI Backend"]
    D[("MongoDB")]
    A["Telegram Bot"]

    U --> T
    T --> M
    M --> F
    F --> B
    B --> D
    B --> A
    A --> T
```

### Architecture Responsibilities

| Component | Responsibility |
|---|---|
| Telegram | User entry point and bot communication |
| Telegram Mini App | In-Telegram marketplace experience |
| Frontend | User interface and marketplace interactions |
| FastAPI | Backend application and API layer |
| MongoDB | Persistent application data |
| Telegram Bot | Notifications and bot-related interactions |

### Technology Stack

| Technology | Purpose |
|---|---|
| Python | Backend programming language |
| FastAPI | Backend API framework |
| MongoDB | Database |
| Telegram Bot API | Bot integration |
| Telegram Mini Apps | In-Telegram application experience |
| Cloudflare Pages | Frontend deployment |
| Heroku | Backend deployment |

---

## Live Deployment

| Component | Deployment |
|---|---|
| Marketplace | [books.omni-net.tech](https://books.omni-net.tech) |
| Telegram Bot | [@hbtubookbot](https://t.me/hbtubookbot) |
| Frontend | [Cloudflare Pages](https://book-bot-96p.pages.dev) |
| Backend | Heroku application: `api-books` |

---

## Project Structure

The exact directory structure should match the current repository. The following describes the logical organization of the application:

```text
book-bot/
│
├── backend/
│   ├── API routes
│   ├── Database integration
│   ├── Business logic
│   ├── Telegram integration
│   └── Configuration
│
├── frontend/
│   ├── Marketplace UI
│   ├── Book discovery
│   ├── My Books
│   ├── Listing management
│   └── Telegram Mini App integration
│
├── bot/
│   ├── Bot commands
│   ├── Notifications
│   └── User interactions
│
├── requirements.txt
├── .env.example
└── README.md
```

> Note: This is a conceptual structure, not a verified representation of every directory in the current repository.

---

## Getting Started

### Prerequisites

Before running the project, prepare:

- Python environment compatible with the backend dependencies.
- MongoDB instance.
- Telegram Bot Token from [@BotFather](https://t.me/BotFather).
- Frontend development environment compatible with the existing frontend project.

### 1. Clone the Repository

```bash
git clone https://github.com/softmountain83732/book-bot.git
cd book-bot
```

### 2. Set Up Python Environment

```bash
python -m venv venv
```

Activate the environment.

**Windows:**

```bash
venv\Scripts\activate
```

**Linux / macOS:**

```bash
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file using the project's environment template.

Example configuration keys:

```env
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
MONGODB_URI=your_mongodb_connection_string
DATABASE_NAME=your_database_name
```

Additional configuration may be required depending on the existing backend implementation.

Never commit actual credentials or production secrets to Git.

### 5. Configure the Telegram Mini App

Configure the Mini App entry point through Telegram Bot settings.

Set the application URL to the deployed frontend or your local development frontend, depending on the environment.

Ensure the frontend and backend are configured to communicate with the correct API endpoint.

### 6. Run the Backend

Use the actual FastAPI application entry point defined in the repository.

For example, if the application instance is exposed as `app` in `main.py`:

```bash
uvicorn main:app --reload
```

For production, use the deployment configuration appropriate to the hosting environment rather than development reload mode.

### 7. Run the Frontend

Install the frontend dependencies and start the development server using the package scripts provided by the frontend project.

```bash
npm install
npm run dev
```

---

## Core User Workflows

### Buyer Workflow

```mermaid
flowchart TD
    A["Open Telegram Bot"] --> B["Launch Marketplace"]
    B --> C["Browse Available Books"]
    C --> D["Select a Book"]
    D --> E["Review Listing"]
    E --> F["Contact / Buyer Interaction"]
    F --> G["Telegram Confirmation"]
```

### Seller Workflow

```mermaid
flowchart TD
    A["Open Marketplace"] --> B["Create Book Listing"]
    B --> C["Publish Listing"]
    C --> D["Manage My Books"]
    D --> E["Edit Listing Information"]
    E --> F["Maintain Listing"]
```

These diagrams describe the intended high-level user journeys. Exact checkout, payment, and delivery mechanisms should be documented separately according to the implemented functionality.

---

## Database

MongoDB is used as the primary persistent data store.

The database is responsible for storing application information such as book listings and other marketplace-related records.

The exact collection names, schemas, indexes, and relationships should be documented from the current database implementation.

### Database Design Considerations

- Keep book listings consistent.
- Validate user-provided listing information.
- Preserve data integrity during listing updates.
- Handle missing or deleted listings safely.
- Avoid exposing sensitive user information.
- Use appropriate indexes for frequently queried fields.

---

## API Documentation

The backend is powered by FastAPI.

Where enabled, FastAPI provides interactive API documentation through:

| Endpoint | Purpose |
|---|---|
| `/docs` | Swagger UI |
| `/redoc` | ReDoc API reference |
| `/openapi.json` | OpenAPI specification |

Replace these with the actual deployed API base URL and endpoint availability.

API routes and request/response schemas should be documented from the backend source code rather than assumed.

---

## Security Considerations

Security is important because the application connects Telegram identities, marketplace activity, and persistent user data.

Recommended security practices:

- Keep Telegram Bot Tokens and database credentials private.
- Validate Telegram Mini App authentication data on the backend.
- Never trust frontend-provided user identity without server-side verification.
- Validate and sanitize user input.
- Apply appropriate authorization checks to listing modifications.
- Restrict administrative operations to authorized users.
- Avoid exposing internal exceptions or sensitive database information.
- Use HTTPS for production communication.
- Keep dependencies updated and review security advisories.

---

## Deployment

The project currently uses separate deployment services for its frontend and backend.

### Frontend

Hosted through Cloudflare Pages.

Production URL:

https://books.omni-net.tech

### Backend

Hosted through Heroku.

The backend requires its environment variables to be configured through the hosting provider's secure configuration system.

### Deployment Checklist

Before deploying a new version:

- Verify required environment variables.
- Confirm MongoDB connectivity.
- Verify the Telegram Bot configuration.
- Check frontend API configuration.
- Run application tests.
- Confirm production URLs and HTTPS.
- Verify bot notification functionality.
- Perform a basic marketplace smoke test.

Never use production data for destructive testing.

---

## Development Guidelines

Contributions and improvements should follow these principles:

1. Preserve existing application behavior unless a change is intentional.
2. Keep business logic separate from presentation logic.
3. Validate inputs on the backend.
4. Avoid unnecessary database queries.
5. Handle API and Telegram errors consistently.
6. Keep configuration and secrets outside source code.
7. Add regression tests when fixing bugs.
8. Document new commands, API routes, and features.
9. Avoid unnecessary dependencies.
10. Keep the frontend and backend contracts synchronized.

---

## Roadmap

Potential areas for continued improvement:

- [ ] Improved book discovery and search.
- [ ] Enhanced listing management.
- [ ] More detailed marketplace filtering.
- [ ] Improved seller and buyer communication.
- [ ] Better administrative management tools.
- [ ] Expanded automated test coverage.
- [ ] Database query and index optimization.
- [ ] Improved operational monitoring.
- [ ] More comprehensive API documentation.

This roadmap represents potential improvements, not a claim that these features are already implemented.

---

## Contributing

Contributions are welcome.

Before submitting changes:

1. Review the existing architecture.
2. Understand the affected functionality.
3. Keep changes focused and maintainable.
4. Test the affected workflows.
5. Avoid committing environment files or secrets.
6. Provide a clear description of the changes.

For major architectural changes, discuss the proposed approach before implementation.

---

## License

No license information is currently specified.

A license should be selected and added to the repository before permitting external reuse, redistribution, or modification.

---

## Project

**HBTU Book Marketplace**

A student-focused marketplace built to make academic book discovery and reuse easier within the HBTU community.

- Website: https://books.omni-net.tech
- Telegram: https://t.me/hbtubookbot

<p align="center">
  <strong>Making academic resources more accessible, one book at a time.</strong>
</p>
