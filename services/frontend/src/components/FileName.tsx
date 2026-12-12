/** A file name in Hebrew text, isolated and laid out left to right as in a file manager: "תקנון מקיף.pdf" keeps
 *  ".pdf" right after the name instead of showing as "pdf.תקנון מקיף". */
export default function FileName({ name }: { name: string }) {
  return <bdi dir="ltr">{name}</bdi>;
}
