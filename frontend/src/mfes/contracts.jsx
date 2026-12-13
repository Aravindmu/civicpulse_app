import { Component } from "react";

/**
 * Lightweight Cross-MFE Event Bus (decouples Citizen, Rewards, and Admin MFEs).
 */
class MfeEventBus {
  constructor() {
    this.target = new EventTarget();
  }

  emit(eventName, detail = {}) {
    this.target.dispatchEvent(new CustomEvent(eventName, { detail }));
  }

  on(eventName, handler) {
    const listener = (e) => handler(e.detail);
    this.target.addEventListener(eventName, listener);
    return () => this.target.removeEventListener(eventName, listener);
  }
}

export const mfeBus = new MfeEventBus();

export const MFE_EVENTS = {
  POINTS_UPDATED: "civicpulse:points-updated",
  NAVIGATE_TAB: "civicpulse:navigate-tab",
  NOTIFY_BANNER: "civicpulse:notify-banner",
};

/**
 * Isolates failures inside an individual Micro-Frontend so one MFE crash never breaks the Shell.
 */
export class MfeErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, message: "" };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, message: error?.message || "Micro-frontend failed to load." };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-6 text-center">
          <h3 className="text-sm font-semibold text-rose-900">
            {this.props.name || "Module"} encountered an error
          </h3>
          <p className="mt-1 text-xs text-rose-700">{this.state.message}</p>
          <button
            type="button"
            onClick={() => this.setState({ hasError: false, message: "" })}
            className="mt-3 rounded-md bg-rose-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-rose-800"
          >
            Retry Module
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
