import Link from "next/link";

/** The app bar with the brand only, for pages that render without the signed-in user (errors, not found). */
export default function BrandBar() {
  return (
    <header className="app-bar">
      <div className="app-bar-inner"><Link href="/" className="brand" aria-label="עוגן, לדף הבית">עוגן</Link></div>
    </header>
  );
}
