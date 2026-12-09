type Node = any;
export interface LinkCardProps {
  title: Node;
  /** image URL — sits bottom-right at 50% width (45% on mobile) */
  image?: string;
  imageAlt?: string;
  href?: string;
  as?: string;
  className?: string;
  children?: Node;
  [key: string]: any;
}
export declare function LinkCard(props: LinkCardProps): Node;
