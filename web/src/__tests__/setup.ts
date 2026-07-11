import "@testing-library/jest-dom";

/* ResizeObserver stub — needed by Radix UI components in jsdom */
globalThis.ResizeObserver = class ResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
};

/* scrollIntoView stub — needed by components that scroll to bottom */
Element.prototype.scrollIntoView = () => {};
