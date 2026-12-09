type Node = any;
export interface StatCardProps {
  /** small uppercase kicker, e.g. "Производство" */
  label?: string;
  /** the numeral, e.g. "75" or "2.8" */
  value: Node;
  /** unit after the numeral, e.g. "т", "млн ₸" */
  unit?: string;
  caption?: string;
  /** light = white card · yellow = cream accent · dark = black with yellow numeral */
  tone?: 'light' | 'yellow' | 'dark';
  className?: string;
  [key: string]: any;
}
export declare function StatCard(props: StatCardProps): Node;
