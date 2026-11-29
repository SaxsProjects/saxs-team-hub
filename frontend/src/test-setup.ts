import "@testing-library/jest-dom/vitest";

// Shared test setup: give each test a clean sessionStorage.
beforeEach(() => {
  sessionStorage.clear();
  localStorage.clear();
});

// jsdom has no scrolling; the app scrolls to the top on each page change.
window.scrollTo = (() => {}) as typeof window.scrollTo;
