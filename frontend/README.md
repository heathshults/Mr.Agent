```javascript
// In any JavaScript file (React, Vue, vanilla, etc.)
import Auth from "./auth.js";

// Usage
Auth.register("user@example.com", "password123", "John Doe").then(
  ({ user, token }) => {
    console.log("Registered:", user);
    // Store token and user globally or in a state management solution
  },
);

// Check auth
if (Auth.isAuthenticated()) {
  console.log("Welcome:", Auth.getCurrentUser().name);
}

// Protected fetch example
Auth.fetchProtected("/api/protected-data")
  .then((res) => res.json())
  .then((data) => console.log(data));
```
