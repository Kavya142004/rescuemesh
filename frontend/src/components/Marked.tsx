/** A text in which the words that explain the answer of the network are marked. */
export function Marked({ text, words }: { text: string; words: string[] }) {
  return text.split(/([\p{L}\d']+)/u).map((part, i) =>
    words.includes(part.toLowerCase().replaceAll("'", "")) ? (
      <mark
        key={i}
        className="rounded-sm bg-accent-soft px-0.5 font-semibold text-accent-ink"
      >
        {part}
      </mark>
    ) : (
      part
    ),
  );
}
