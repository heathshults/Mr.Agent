/**
 * Auth Module for Membership, Authentication & Authorization
 *
 * This is a lightweight JavaScript module that can be dropped into ANY webapp
 * (vanilla JS, React, Vue, Svelte, etc.).
 *
 * Features:
 * - User registration & login
 * - JWT-style token handling (in real apps, backend issues real JWTs)
 * - Persistent storage via localStorage
 * - Role-based authorization
 * - Protected fetch helper
 *
 * WARNING: This is a starting template. For production you MUST:
 * 1. Replace mock API calls with real backend endpoints
 * 2. Use proper password hashing (bcrypt) on backend
 * 3. Use a real JWT library (jsonwebtoken on backend, jwt-decode on frontend)
 * 4. Add email verification, rate limiting, etc.
 */

export class Auth {
  constructor() {
    this.currentUser = null;
    this.token = null;
    this.loadFromStorage();
  }

  loadFromStorage() {
    const userStr = localStorage.getItem("auth_user");
    const token = localStorage.getItem("auth_token");

    if (userStr && token) {
      try {
        this.currentUser = JSON.parse(userStr);
        this.token = token;
      } catch (e) {
        this.clearStorage();
      }
    }
  }

  clearStorage() {
    localStorage.removeItem("auth_user");
    localStorage.removeItem("auth_token");
    this.currentUser = null;
    this.token = null;
  }

  async register(email, password, name = "") {
    // TODO: Replace with real API call to your backend
    // Example: await fetch('/api/auth/register', { method: 'POST', body: JSON... })

    const user = {
      id: Date.now(),
      email,
      name: name || email.split("@")[0],
      roles: ["user"], // default role
      createdAt: new Date().toISOString(),
    };

    const token = `mock-jwt-${Date.now()}`; // In real app: backend returns real JWT

    this.currentUser = user;
    this.token = token;

    localStorage.setItem("auth_user", JSON.stringify(user));
    localStorage.setItem("auth_token", token);

    return { user, token };
  }

  async login(email, password) {
    // TODO: Replace with real API call
    let user = JSON.parse(localStorage.getItem("auth_user"));

    if (!user) {
      return await this.register(email, password);
    }

    const token = `mock-jwt-${Date.now()}`;

    this.currentUser = user;
    this.token = token;
    localStorage.setItem("auth_token", token);

    return { user, token };
  }

  logout() {
    this.clearStorage();
  }

  getCurrentUser() {
    return this.currentUser;
  }

  getToken() {
    return this.token;
  }

  isAuthenticated() {
    return !!this.currentUser && !!this.token;
  }

  hasRole(role) {
    if (!this.currentUser) return false;
    return this.currentUser.roles.includes(role);
  }

  // Helper for protected API calls
  async fetchProtected(url, options = {}) {
    if (!this.isAuthenticated()) {
      throw new Error("Authentication required");
    }

    return fetch(url, {
      ...options,
      headers: {
        ...options.headers,
        Authorization: `Bearer ${this.token}`,
        "Content-Type": "application/json",
      },
    });
  }

  // Example: protect a route/component
  withAuthCheck(callback) {
    if (!this.isAuthenticated()) {
      window.location.href = "/login";
      return;
    }
    callback();
  }
}

// Export singleton instance (works in both modules and global scope)
export default new Auth();
