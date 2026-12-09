type Node = any;
export interface SectionTitleProps {
  /** the label / heading text */
  children?: Node;
  /** label = site (12px caps orange) · heading = vacancy-portal variant (32px/600 dark) */
  variant?: 'label' | 'heading';
  /** element for the text (default div for label, h2 for heading) */
  as?: string;
  crossColor?: 'orange' | 'gray' | 'white' | 'black';
  /** pad colour behind crosses — match the section background */
  crossBg?: 'white' | 'transparent' | 'inherit' | 'surface' | 'dark';
  onDark?: boolean;
  className?: string;
  [key: string]: any;
}
export declare function SectionTitle(props: SectionTitleProps): Node;
