import { act, render, screen, fireEvent, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ScratchCardTile } from "../components/ScratchCardTile";
import { ReportLocationMap } from "../components/ReportLocationMap";
import { SvgBarChart } from "../components/SvgBarChart";
import { AuthPage } from "../features/auth/AuthPage";
import { SplashScreen } from "../features/auth/SplashScreen";
import { AuthProvider } from "../context/AuthContext";
import { apiClient } from "../api/client";
import CitizenMfe from "../mfes/citizen/CitizenMfe";

describe("CivicPulse MFE Components (Zero Canvas)", () => {
  beforeEach(() => {
    vi.spyOn(apiClient, "get").mockResolvedValue({ data: { user: null, data: [] } });
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders ScratchCardTile using SVG mask without any canvas element", () => {
    const onReveal = vi.fn().mockResolvedValue(undefined);
    const onClaim = vi.fn().mockResolvedValue(undefined);
    const { container } = render(
      <ScratchCardTile
        card={{
          id: 1,
          card_code: "SCR-TEST1234",
          status: "UNSCRATCHED",
          reward_label: "Scratch to reveal your reward",
          expires_at: new Date(Date.now() + 86400000).toISOString(),
        }}
        onReveal={onReveal}
        onClaim={onClaim}
      />
    );
    expect(container.querySelector("canvas")).toBeNull();
    expect(container.querySelector("svg")).not.toBeNull();
    const btn = screen.getByRole("button", { name: /Quick Reveal/i });
    fireEvent.click(btn);
    expect(onReveal).toHaveBeenCalledWith(1);
  });

  it("renders SvgBarChart using SVG without canvas", () => {
    const { container } = render(
      <SvgBarChart
        items={[{ name: "Central Ward", approved_snaps: 12, complaints: 5 }]}
        labelKey="name"
        valueKey="approved_snaps"
        secondaryKey="complaints"
      />
    );
    expect(container.querySelector("canvas")).toBeNull();
    expect(screen.getByText("Central Ward")).toBeInTheDocument();
  });

  it("maps valid report coordinates and omits invalid coordinates", () => {
    const { rerender } = render(<ReportLocationMap latitude="8.558120" longitude="76.881540" />);
    expect(screen.getByTitle("Reported location map").getAttribute("src")).toContain("marker=8.55812");

    rerender(<ReportLocationMap latitude="" longitude="76.881540" />);
    expect(screen.queryByTitle("Reported location map")).not.toBeInTheDocument();
  });

  it("explains denied location permission and provides manual complaint coordinates", async () => {
    apiClient.get.mockResolvedValue({
      data: { summary: null, wards: [], categories: [], snaps: [], masterPins: [], complaints: [] },
    });
    const originalGeolocation = Object.getOwnPropertyDescriptor(navigator, "geolocation");
    Object.defineProperty(navigator, "geolocation", {
      configurable: true,
      value: { getCurrentPosition: (_success, onError) => onError({ code: 1 }) },
    });

    try {
      render(
        <CitizenMfe
          tab="complaints"
          user={{}}
          refreshUser={vi.fn()}
          notifications={[]}
          wsConnected={false}
          markRead={vi.fn()}
          markAllRead={vi.fn()}
          onNavigateTab={vi.fn()}
        />
      );
      fireEvent.click(await screen.findByRole("button", { name: /Use my location/i }));

      expect(await screen.findByText(/Location permission was denied/i)).toBeInTheDocument();
      expect(screen.getByLabelText("Latitude")).toBeInTheDocument();
      expect(screen.getByLabelText("Longitude")).toBeInTheDocument();
    } finally {
      if (originalGeolocation) {
        Object.defineProperty(navigator, "geolocation", originalGeolocation);
      } else {
        delete navigator.geolocation;
      }
    }
  });

  it("renders AuthPage citizen and municipal portal tabs", async () => {
    render(
      <AuthProvider>
        <AuthPage />
      </AuthProvider>
    );
    await act(async () => {
      await Promise.resolve();
    });
    expect(screen.getByText(/CivicPulse Municipal Platform/i)).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /Municipal Staff/i })).toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: /Verify \/ Reset/i })).not.toBeInTheDocument();
  });

  it("shows administrator-managed personnel registration guidance on the staff tab", async () => {
    render(
      <AuthProvider>
        <AuthPage />
      </AuthProvider>
    );
    await act(async () => {
      await Promise.resolve();
    });
    fireEvent.click(screen.getByRole("tab", { name: /Municipal Staff/i }));
    expect(screen.getByText(/Municipal personnel access/i)).toBeInTheDocument();
    expect(screen.getByText(/invitation from an authorized administrator/i)).toBeInTheDocument();
  });

  it("submits municipal staff registration with an invitation code", async () => {
    const postSpy = vi.spyOn(apiClient, "post").mockResolvedValue({
      data: { message: "Registration submitted. Verify your email." },
    });
    render(
      <AuthProvider>
        <AuthPage />
      </AuthProvider>
    );
    await act(async () => {
      await Promise.resolve();
    });

    fireEvent.click(screen.getByRole("tab", { name: /Municipal Staff/i }));
    fireEvent.click(screen.getByRole("button", { name: /Register with an invitation/i }));
    fireEvent.change(screen.getByLabelText(/Invitation Code/i), { target: { value: "secure-invite-code" } });
    fireEvent.change(screen.getByLabelText(/First Name/i), { target: { value: "Casey" } });
    fireEvent.change(screen.getByLabelText(/Last Name/i), { target: { value: "Officer" } });
    fireEvent.change(screen.getByLabelText(/^Username$/i), { target: { value: "casey_officer" } });
    fireEvent.change(screen.getByLabelText(/Municipal Email/i), { target: { value: "casey@example.com" } });
    fireEvent.change(screen.getByLabelText(/Password \(min 8 chars\)/i), { target: { value: "StrongPassword!123" } });
    fireEvent.click(screen.getByRole("button", { name: /Submit Staff Registration/i }));

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith("/bff/auth/staff-register/", {
        invitation_code: "secure-invite-code",
        username: "casey_officer",
        email: "casey@example.com",
        password: "StrongPassword!123",
        first_name: "Casey",
        last_name: "Officer",
      });
    });
    expect(await screen.findByText(/Verify Staff Email/i)).toBeInTheDocument();
  });

  it("renders the animated splash illustration accessibly", () => {
    const { container } = render(<SplashScreen />);
    expect(screen.getByRole("main", { name: /Loading CivicPulse/i })).toBeInTheDocument();
    expect(container.querySelector(".splash-color-reveal")).not.toBeNull();
    expect(screen.getByText(/Preparing your city portal/i)).toBeInTheDocument();
  });
});
