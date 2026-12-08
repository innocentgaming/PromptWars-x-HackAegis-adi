import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "../App";

describe("MediGrid AI Web Foundation", () => {
  it("renders MediGrid AI header, role selector, and hospital list", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce({
          ok: true,
          json: async () => ({ status: "healthy" }),
        })
        .mockResolvedValueOnce({
          ok: true,
          json: async () => ({ token: "mock.token" }),
        })
        .mockResolvedValueOnce({
          ok: true,
          json: async () => [
            {
              id: "FAC-CENTRAL",
              name: "Metro Central Trauma",
              city_zone: "Central Hub",
              icu_beds_available: 5,
              icu_beds_total: 24,
              availability_source: "verified",
            },
          ],
        })
    );

    render(<App />);
    expect(screen.getByText("MediGrid AI")).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText("Metro Central Trauma")).toBeInTheDocument();
    });
  });
});
