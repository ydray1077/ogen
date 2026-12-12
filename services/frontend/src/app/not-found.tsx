import Link from "next/link";
import MaybeNav from "@/components/MaybeNav";

export default function NotFound() {
  return (
    <>
      <MaybeNav />
      <main>
        <section className="card status-page" aria-labelledby="nf-title">
          <span className="empty-icon" aria-hidden="true">?</span>
          <h1 id="nf-title">הדף לא נמצא</h1>
          <p>ייתכן שהקישור ישן או שגוי.</p>
          <p><Link href="/" className="button">לדף הבית</Link></p>
        </section>
      </main>
    </>
  );
}
