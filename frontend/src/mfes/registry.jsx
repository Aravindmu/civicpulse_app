import { lazy, Suspense } from "react";
import { SkeletonList } from "../components/UI";
import { MfeErrorBoundary } from "./contracts";

export const MFE_MANIFEST = {
  citizen: {
    id: "mfe-citizen",
    name: "Citizen Services & Snap MFE",
    bffEndpoint: "/api/v1/bff/citizen/bootstrap/",
    version: "1.0.0",
  },
  rewards: {
    id: "mfe-rewards",
    name: "Gamification, Scratch Cards & Marketplace MFE",
    bffEndpoint: "/api/v1/bff/rewards/hub/",
    version: "1.0.0",
  },
  admin: {
    id: "mfe-admin",
    name: "Municipal Operations & Verification MFE",
    bffEndpoint: "/api/v1/bff/admin/bootstrap/",
    version: "1.0.0",
  },
};

const CitizenMfeRemote = lazy(() => import("./citizen/CitizenMfe"));
const RewardsMfeRemote = lazy(() => import("./rewards/RewardsMfe"));
const AdminMfeRemote = lazy(() => import("./admin/AdminMfe"));

const REMOTES = {
  citizen: CitizenMfeRemote,
  rewards: RewardsMfeRemote,
  admin: AdminMfeRemote,
};

export function MfeMount({ mfeKey, ...props }) {
  const Component = REMOTES[mfeKey];
  const meta = MFE_MANIFEST[mfeKey];
  if (!Component) return null;

  return (
    <MfeErrorBoundary name={meta?.name}>
      <Suspense fallback={<SkeletonList count={4} />}>
        <Component {...props} mfeMeta={meta} />
      </Suspense>
    </MfeErrorBoundary>
  );
}
