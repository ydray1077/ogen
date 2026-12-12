import LoadingStatus from "@/components/LoadingStatus";
import MaybeNav from "@/components/MaybeNav";

/** One general skeleton for every page while it loads. It renders the real app bar, so the bar does not flicker. */
export default async function Loading() {
  return (
    <>
      <MaybeNav />
      <main aria-busy="true">
        <LoadingStatus />
        <div className="skeleton-page" aria-hidden="true">
          <span className="skeleton line title" />
          <span className="skeleton line short" />
          <div className="skeleton card-block" />
          <div className="skeleton card-block" />
        </div>
      </main>
    </>
  );
}
