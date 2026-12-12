import type { Metadata } from "next";
import AlertTabs from "@/components/AlertTabs";
import Forbidden from "@/components/Forbidden";
import Nav from "@/components/Nav";
import { currentUser } from "@/lib/auth";
import { attempt, openAlerts } from "@/lib/data";
import { call } from "@/lib/records";
import MembersForm, { type Member } from "./MembersForm";

export const metadata: Metadata = { title: "מי רואה את ההתראות" };

export default async function AlertMembers() {
  const me = await currentUser();
  if (!me.permissions.includes("alerts.manage")) {
    return (<><Nav me={me} /><main><Forbidden permission="alerts.manage" /></main></>);
  }
  const [data, open] = await Promise.all([
    call<{ owners: Member[]; members: Member[]; staff: Member[] }>("/alerts/members", { staffId: me.staff_id }),
    attempt(() => openAlerts(me.staff_id)),
  ]);
  return (
    <>
      <Nav me={me} />
      <main>
        <AlertTabs active="members" open={open.ok ? open.data.length : null} canRules canManage />
        <MembersForm owners={data.owners} members={data.members} staff={data.staff} />
      </main>
    </>
  );
}
