import { ShieldCheck } from "lucide-react";

export function SplashScreen() {
  return (
    <main className="splash-screen" aria-label="Loading CivicPulse">
      <div className="splash-hairline splash-hairline-one" />
      <div className="splash-hairline splash-hairline-two" />
      <section className="splash-content" aria-live="polite">
        <div className="splash-mark">
          <ShieldCheck aria-hidden="true" />
        </div>
        <p className="splash-kicker">A better city, together</p>
        <h1>CivicPulse</h1>
        <p className="splash-caption">Connecting people to the places they call home.</p>
        <svg className="splash-illustration" viewBox="0 0 360 220" role="img" aria-label="A city skyline being drawn and brought to life with colour">
          <defs>
            <clipPath id="splash-color-clip">
              <circle className="splash-color-reveal" cx="178" cy="134" r="170" />
            </clipPath>
          </defs>
          <g className="splash-city-color" clipPath="url(#splash-color-clip)">
            <path d="M22 184h316v14H22z" fill="#68d9b2" />
            <path d="M48 184v-65h48v65z" fill="#f3b77b" />
            <path d="M57 131h9v12h-9zm19 0h9v12h-9zm-19 22h9v12h-9zm19 0h9v12h-9z" fill="#fff3d4" />
            <path d="M119 184V82h54v102z" fill="#92c9fb" />
            <path d="M129 96h11v13h-11zm23 0h11v13h-11zm-23 23h11v13h-11zm23 0h11v13h-11zm-23 23h11v13h-11zm23 0h11v13h-11z" fill="#eaf7ff" />
            <path d="M133 82l13-23 13 23z" fill="#f3b77b" />
            <path d="M194 184v-78h46v78z" fill="#a8dbb3" />
            <path d="M203 119h9v12h-9zm18 0h9v12h-9zm-18 21h9v12h-9zm18 0h9v12h-9z" fill="#f3fff2" />
            <path d="M257 184v-54h39v54z" fill="#f0a9a2" />
            <path d="M265 139h8v10h-8zm15 0h8v10h-8zm-15 18h8v10h-8zm15 0h8v10h-8z" fill="#fff1e9" />
            <circle cx="302" cy="53" r="19" fill="#f5cb6b" />
            <path d="M25 184q12-25 24 0m242 0q14-32 28 0" fill="#76bd83" />
          </g>
          <g className="splash-city-line" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round">
            <path d="M22 184h316M48 184v-65h48v65M57 131h9m10 0h9m-28 22h9m10 0h9M119 184V82h54v102M129 96h11m12 0h11m-34 23h11m12 0h11m-34 23h11m12 0h11M133 82l13-23 13 23M194 184v-78h46v78M203 119h9m9 0h9m-27 21h9m9 0h9M257 184v-54h39v54M265 139h8m7 0h8m-23 18h8m7 0h8" />
            <path d="M22 198h316M302 34v-9m0 56v-9m-19-19h-9m56 0h-9m-33-14-6-6m42 42-6-6m0-30 6-6m-42 42 6-6" />
            <path d="M25 184q12-25 24 0m242 0q14-32 28 0" />
          </g>
        </svg>
        <div className="splash-loading"><span /> Preparing your city portal</div>
      </section>
    </main>
  );
}
