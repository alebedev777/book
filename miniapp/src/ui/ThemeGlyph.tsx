type Props = { id: string };

export function ThemeGlyph({ id }: Props) {
  return (
    <svg viewBox="0 0 24 24" className="glyph" aria-hidden="true">
      {glyph(id)}
    </svg>
  );
}

function glyph(id: string) {
  switch (id) {
    case "adventure":
      return (
        <>
          <path d="M3.8 14.2 12 5.6l8.2 8.6" />
          <path d="M6.2 14.2h11.6L16 18.2H8z" />
          <path d="M12 5.6v8.6" />
          <path d="M12 5.6V3.8l2.3.7-2.3.9" />
          <path d="M3.6 19.4c1.6.85 3.2.85 4.8 0s3.2-.85 4.8 0 3.2.85 4.8 0 3.2-.85 4.8 0" />
        </>
      );
    case "school":
      return (
        <>
          <path d="M8 8.6h8c1.2 0 2.15 1 2.15 2.15v6.9c0 1.1-.9 2-2 2H7.85c-1.1 0-2-.9-2-2v-6.9C5.85 9.6 6.8 8.6 8 8.6z" />
          <path d="M9.2 8.6V6.85c0-1.4 1.25-2.45 2.8-2.45s2.8 1.05 2.8 2.45V8.6" />
          <path d="M8.2 13.3h7.6" />
          <path d="M12 13.3v2.4" />
          <path d="M8.6 16.6h2.2" />
        </>
      );
    case "own":
      return ownStoryGlyph();
    case "home":
      return (
        <>
          <path d="M3.8 11.4 12 4.8l8.2 6.6" />
          <path d="M6.3 10.6V19.2h11.4v-8.6" />
          <path d="M15.8 7.5V5.4h2v3.4" />
          <rect x="10.15" y="12.1" width="3.7" height="3.5" rx=".5" />
          <path d="M10.4 19.2v-3.3h3.2v3.3" />
        </>
      );
    case "peers":
      return (
        <>
          <path d="M12 3.4 18.6 10 12 16.6 5.4 10z" />
          <path d="M12 3.4v13.2" />
          <path d="M5.4 10h13.2" />
          <path d="M12 16.6c.15 1.7-.85 2.45.55 3.7" />
          <path d="M12.7 20.15c.75.2 1.4-.2 1.85.6" />
        </>
      );
    case "family":
      return (
        <>
          <circle cx="7.1" cy="7.6" r="2" />
          <path d="M4.1 17.8c.4-2.9 1.6-4.3 3-4.3s2.6 1.4 3 4.3" />
          <circle cx="16.9" cy="7.6" r="2" />
          <path d="M13.9 17.8c.4-2.9 1.6-4.3 3-4.3s2.6 1.4 3 4.3" />
          <circle cx="12" cy="10.6" r="1.6" />
          <path d="M9.6 18.8c.3-2.3 1.2-3.4 2.4-3.4s2.1 1.1 2.4 3.4" />
        </>
      );
    case "hard":
      return (
        <>
          <path d="M4.2 12c0-4.4 3.5-7.4 7.8-7.4s7.8 3 7.8 7.4" />
          <path d="M12 12v6.2c0 1.2.8 1.85 1.85 1.85" />
          <path d="M4.2 12c1.3-1.2 2.55-1.2 3.85 0 1.3-1.2 2.55-1.2 3.85 0 1.3-1.2 2.55-1.2 3.85 0 1.3-1.2 2.55-1.2 3.85 0" />
        </>
      );
    case "responsibility":
      return (
        <>
          <circle cx="12" cy="12" r="7.25" />
          <path d="M8.8 12.2 11 14.4 15.4 9.8" />
        </>
      );
    case "empathy":
      return (
        <path d="M12 18.6s-6.2-3.8-6.2-7.6a3.4 3.4 0 0 1 6.2-1.9 3.4 3.4 0 0 1 6.2 1.9c0 3.8-6.2 7.6-6.2 7.6z" />
      );
    case "patience":
      return (
        <>
          <path d="M12 19.5V10" />
          <path d="M12 12.2c.2-3.4 2.6-5.4 5.6-5.6-1.2 3.2-3 5-5.6 5.6z" />
          <path d="M12 14.4c-.2-2.6-2.4-4.4-5.2-4.6 1 2.6 2.6 4.2 5.2 4.6z" />
        </>
      );
    case "honesty":
      return (
        <>
          <path d="M12 3.8 19.2 12 12 20.2 4.8 12 12 3.8z" />
          <path d="M12 9.2v3.2" />
          <path d="M12 15.6h.01" />
        </>
      );
    case "courage":
      return <path d="M3.8 18.2 9.2 9.4l3.1 4.2 2.2-3.1 5.7 7.7H3.8z" />;
    case "friendship":
      return (
        <>
          <circle cx="9" cy="12" r="4.2" />
          <circle cx="15" cy="12" r="4.2" />
        </>
      );
    case "anger_management":
      return (
        <path d="M12 19.4c3.3 0 5.4-2.2 5.4-5 0-3.2-2.2-4.2-2.2-6.8-1.6 1.8-1.8 2.8-2.6 4.4-.8-1.8-.9-3.4-1-4.2-1.7 2.4-4.4 4-4.4 6.6 0 2.8 2 5 5 5z" />
      );
    case "sharing":
      return (
        <>
          <path d="M5.5 10.2h13v8.2h-13z" />
          <path d="M12 10.2v8.2" />
          <path d="M12 10.2c-1.6-2.6-4.4-2.2-4.6 0" />
          <path d="M12 10.2c1.6-2.6 4.4-2.2 4.6 0" />
        </>
      );
    default:
      return ownStoryGlyph();
  }
}

function ownStoryGlyph() {
  return (
    <>
      <path d="M4.4 8.2c2.4-1.4 4.9-1.4 7.6.35 2.7-1.75 5.2-1.75 7.6-.35v10.6c-2.4-1.15-4.9-1.15-7.6.45-2.7-1.6-5.2-1.6-7.6-.45z" />
      <path d="M12 8.55v10.5" />
      <path d="M17.4 3.2 18.15 5.05 20.1 5.3 18.65 6.55 19.1 8.45 17.4 7.4 15.7 8.45 16.15 6.55 14.7 5.3 16.65 5.05z" />
    </>
  );
}
