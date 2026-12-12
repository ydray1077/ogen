"use client";
import Link from "next/link";
import { useEffect } from "react";
import BrandBar from "@/components/BrandBar";

/** Any page that failed to load. The app bar is part of each page, so only the brand is shown here. */
export default function PageError({ error, retry }: { error: unknown; retry: () => void }) {
  useEffect(() => { console.error(error); }, [error]);
  return (
    <>
      <BrandBar />
      <main>
        <section className="card status-page" aria-labelledby="err-title">
          <span className="empty-icon warn" aria-hidden="true">⚠</span>
          <h1 id="err-title">משהו השתבש</h1>
          <p>הדף לא נטען בגלל תקלה. מה שכבר נשמר לא נפגע.</p>
          <div className="actions">
            <button type="button" onClick={() => retry()}>טעינה מחדש</button>
            <Link href="/" className="button secondary">לדף הבית</Link>
          </div>
        </section>
      </main>
    </>
  );
}
