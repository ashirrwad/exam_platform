#Online Exam Platform: Backend Foundation

This project is a prototype of a backend system for an online exam platform. It is designed to handle a massive volume of test-takers, ensuring performance, accuracy, and scalability. The platform supports real-time answer submissions, calculates comprehensive results including ranks and percentiles, and provides predictive performance analytics for mock test-takers.

## Core Problems and Solutions

### 🎯 Efficiently Storing User Submissions

This problem focuses on designing a scalable system to store user answers, track correctness, and support subject-wise scoring for submissions.

#### Schema Rationale

We use MongoDB for its flexibility and scalability. The `submissions` collection is designed to be lean and efficient:

```javascript
// Submissions Collection
{
  "submission_id": "uuid",
  "test_id": "test_uuid",      // Indexed for fast test-specific queries
  "user_id": "user_uuid",      // Indexed for user-specific queries
  "question_id": "q_uuid",
  "selected_answer": "A",
  "is_correct": true,
  "marks_earned": 5,
  "subject": "math_basic",     // Indexed for subject-wise aggregation
  "submitted_at": "timestamp"
}
```

- **`test_id`, `user_id`, `question_id`**: A composite unique index on these fields prevents duplicate submissions.
- **`subject`**: Indexing this field is crucial for efficient subject-wise score aggregation.
- **`marks_earned`**: Storing the calculated marks (+5 or -1) at write time simplifies and speeds up the final score calculation.

#### Submission Workflow

The `POST /api/v1/submit-answer` endpoint follows these steps:
1.  **Authentication**: The user's identity is verified via a JWT token.
2.  **Rate Limiting**: To prevent abuse, submissions are rate-limited to 10 per minute per user.
3.  **Validation**: The system checks if the test is active and has not expired.
4.  **Duplicate Check**: It queries the database to ensure the user has not already submitted an answer for the same question. This is a fast operation thanks to the unique index.
5.  **Correctness Calculation**: The submitted answer is compared to the correct answer, and `is_correct` and `marks_earned` are determined.
6.  **Database Write**: The submission document is created and inserted into the `submissions` collection.

This workflow ensures data integrity and provides real-time feedback to the user while being highly scalable.

### 📊 Publishing Final Test Results

This problem involves calculating overall scores, ranks, and percentiles for all users, and publishing a leaderboard for a large group of participants.

#### Algorithm for Rank & Percentile Calculation

The results calculation is triggered as a background task to avoid blocking the API.

1.  **Score Aggregation**: A single MongoDB aggregation pipeline is used to group all submissions by `user_id` and calculate the `total_score` for each user. This is highly efficient.
2.  **Ranking**: The aggregated results are sorted by `total_score` in descending order to determine the rank.
3.  **Percentile Calculation**: The percentile is calculated using the formula:
    `Percentile = (Number of users with score less than your score) / (Total number of users) * 100`

#### Pre-computation vs. On-demand Generation

| Aspect                | Pre-computation (Chosen Approach)                                   | On-demand Generation                                       |
| --------------------- | ------------------------------------------------------------------- | ---------------------------------------------------------- |
| **Result Latency**    | Very low. Results are fetched instantly from the `results` collection. | High. Calculation happens at the time of request.          |
| **Computational Cost**| High initial cost after the test ends. Done once in the background. | Lower initial cost, but repeated for every request.        |
| **Storage Cost**      | Higher. All results are stored in the database.                     | Lower. Only raw submissions are stored.                    |
| **User Experience**   | Excellent. Users get their results immediately.                     | Poor. Users have to wait for results to be calculated.     |

Given the nature of an exam, a fast and responsive user experience is critical, making pre-computation the better choice.

### 🔮 Predictive Results for Future Mock Test Takers

This feature provides mock test takers with a predicted rank and percentile, showing them how they might have performed in a real past exam.

#### Prediction Methodology

The prediction is based on a statistical comparison of a user's mock test score with the score distribution of a real, historical exam (e.g., CAT 2024).

1.  **Fetch Real Exam Distribution**: When a prediction is requested, the system fetches the score distribution from the `results` of the specified real exam. This includes the mean, standard deviation, and a sorted list of all scores.
2.  **Score Comparison**: The user's mock test score is then compared to this distribution.
3.  **Predict Percentile**: The predicted percentile is calculated by finding the position of the user's mock score within the sorted list of real exam scores.
4.  **Predict Rank**: The rank is predicted by counting how many users in the real exam had a score higher than the user's mock score.
5.  **Confidence Score**: A confidence score is generated based on factors like the number of participants in the real exam and how close the user's score is to the mean.

This statistical approach is fast, scalable, and provides valuable real-time feedback without the overhead of complex machine learning models.

## Architecture and Design Patterns

The application follows a layered architecture to separate concerns and enhance maintainability.

-   **`routers`**: Defines the API endpoints and handles HTTP requests and responses.
-   **`services`**: Contains the core business logic. It is kept separate from the web layer.
-   **`repositories`**: Manages all communication with the database. This implements the **Repository Pattern**, which decouples the business logic from the data access layer.
-   **`models`**: Defines the Pydantic models for data validation and schema definition.
-   **Dependency Injection**: FastAPI's dependency injection is used to provide database connections and the current user to the API endpoints, making the code more modular and testable.

## Scalability and Performance

The system is designed with scalability in mind:

-   **Stateless API**: The FastAPI application is stateless, allowing for horizontal scaling behind a load balancer.
-   **Asynchronous Operations**: The use of `async` and `await` ensures that the application can handle a high number of concurrent requests efficiently.
-   **Background Tasks**: Expensive operations like result calculation are offloaded to background tasks, preventing API timeouts and improving responsiveness.
-   **Database Indexing**: A comprehensive indexing strategy is in place to ensure that all common queries are highly performant.
-   **Caching**: A caching layer (e.g., using Redis) can be easily added for frequently accessed data like leaderboards to further reduce database load.

## API Documentation

*The API documentation, including setup instructions and `curl` examples, is preserved from the original README as it was already comprehensive.*

### Setup & Installation

#### Prerequisites
- Python 3.8+
- MongoDB 4.4+
- Redis (optional, for advanced rate limiting)

#### Installation
```bash
# Clone repository
git clone <repo_url>
cd exam_platform

# Install dependencies
pip install -r requirements.txt

# Set environment variables
export MONGODB_URL="mongodb://localhost:27017"

# Run the application
python -m app.main
```

### Quick Start Demo

#### Postman Collection
```bash
# 1. Import the Postman collection and environment
# Files: Exam_Platform.postman_collection.json
#        Exam_Platform_Environment.postman_environment.json

# 2. Start the server
python -m app.main

# 3. In Postman, run the requests in sequence:
# - 🔐 Authentication → Register User
# - 👑 Admin Operations → Create Sample Data
# - 📝 Submit Answers
# - 🏆 Calculate Results
# - 🔮Generate Predictions
```

## Future Enhancements

-   **Advanced Analytics**: Implement machine learning models for more accurate predictions and cheating detection.
-   **Microservices Architecture**: For even greater scalability, the system could be broken down into microservices (e.g., a separate service for submissions, results, and predictions).
-   **Event Streaming**: Use a message queue like Kafka for even more robust and scalable communication between services.
- **Data Archiving Strategy**: Develop a strategy for archiving old test data to manage storage costs and maintain database performance.

