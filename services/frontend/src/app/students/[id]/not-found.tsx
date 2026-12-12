import Link from "next/link";
import MaybeNav from "@/components/MaybeNav";

export default function StudentNotFound() {
  return (
    <>
      <MaybeNav />
      <main>
        <section className="card status-page" aria-labelledby="nf-title">
          <span className="empty-icon" aria-hidden="true">?</span>
          <h1 id="nf-title">תיק התלמיד לא נמצא</h1>
          <p>ייתכן שהקישור שגוי.</p>
          <p><Link href="/students" className="button">לרשימת התלמידים</Link></p>
        </section>
      </main>
    </>
  );
}
