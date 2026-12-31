/**
 * The parts of CLIO's view kit this page uses. The same file has React, which the build points
 * `react` at, so the page and the parts share one.
 */
import type { ComponentProps, ComponentType, ReactNode, SVGProps } from 'react';

type Variant = 'default' | 'outline' | 'secondary' | 'ghost';
type Icon = ComponentType<SVGProps<SVGSVGElement>>;

export const ViewKitProvider: ComponentType<{ children: ReactNode }>;
export const Button: ComponentType<
  ComponentProps<'button'> & { variant?: Variant; size?: 'default' | 'xs' | 'sm' | 'icon' }
>;
export const IconButton: ComponentType<
  Omit<ComponentProps<'button'>, 'children'> & {
    label: string;
    icon: ReactNode;
    variant?: Variant;
  }
>;
export const Checkbox: ComponentType<
  Omit<ComponentProps<'button'>, 'onChange'> & {
    checked?: boolean;
    onCheckedChange?: (checked: boolean) => void;
  }
>;
export const Slider: ComponentType<{
  'aria-label'?: string;
  className?: string;
  min?: number;
  max?: number;
  step?: number;
  value?: number[];
  onValueChange?: (value: number[]) => void;
  onValueCommit?: (value: number[]) => void;
  thumbProps?: (index: number) => ComponentProps<'span'>;
}>;
export const ToggleGroup: ComponentType<{
  'aria-label'?: string;
  className?: string;
  type: 'single';
  size?: 'sm';
  variant?: 'outline';
  value: string;
  onValueChange: (value: string) => void;
  children: ReactNode;
}>;
export const ToggleGroupItem: ComponentType<ComponentProps<'button'> & { value: string }>;
export const DropdownMenu: ComponentType<{ children: ReactNode }>;
export const DropdownMenuTrigger: ComponentType<{ asChild?: boolean; children: ReactNode }>;
export const DropdownMenuContent: ComponentType<{
  align?: 'start' | 'end';
  children: ReactNode;
}>;
export const DropdownMenuItem: ComponentType<{ onSelect?: () => void; children: ReactNode }>;
export const StateView: ComponentType<{
  kind: 'loading' | 'error' | 'too-large' | 'no-preview';
  size: 'viewer';
  title: string;
  detail?: string;
  action?: { label: string; icon?: ReactNode; onClick: () => void };
}>;
export const CloseIcon: Icon;
export const RemoveIcon: Icon;
export const RetryIcon: Icon;

/** A token of the theme in use, as `#rrggbb`: WebGL reads no CSS variables. */
export function readThemeColor(token: 'primary'): string;
export function resolveThemeColor(expression: string): string;
/** Another value for each theme, light or dark. */
export function useThemeKey(): string;
