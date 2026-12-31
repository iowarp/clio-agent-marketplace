/**
 * The parts of CLIO's view kit this page uses. The same file has React, which the build points
 * `react` at, so the page and the parts share one.
 */
import type { ComponentProps, ComponentType, ReactNode, SVGProps } from 'react';

type Icon = ComponentType<SVGProps<SVGSVGElement>>;

export const ViewKitProvider: ComponentType<{ children: ReactNode }>;
export const Badge: ComponentType<ComponentProps<'span'> & { variant?: string }>;
export const Button: ComponentType<ComponentProps<'button'> & { variant?: string; size?: string }>;
export const IconButton: ComponentType<
  Omit<ComponentProps<'button'>, 'children'> & { label: string; icon: ReactNode }
>;
export const StateView: ComponentType<{
  kind: 'loading' | 'error' | 'empty';
  size?: 'panel' | 'viewer';
  title: string;
  detail?: string;
  action?: { label: string; onClick: () => void };
}>;
export const Tabs: ComponentType<
  ComponentProps<'div'> & { value: string; onValueChange?: (value: string) => void }
>;
export const TabsContent: ComponentType<ComponentProps<'div'> & { value: string }>;
export const Tooltip: ComponentType<{ children: ReactNode }>;
export const TooltipTrigger: ComponentType<ComponentProps<'button'> & { asChild?: boolean }>;
export const TooltipContent: ComponentType<
  ComponentProps<'div'> & { align?: 'start' | 'center' | 'end'; side?: 'top' | 'bottom' }
>;
export const AddIcon: Icon;
export const CloseIcon: Icon;
export const HelpIcon: Icon;
export const RemoveIcon: Icon;
export const RetryIcon: Icon;

/** Class names, the later of two that disagree. */
export function cn(...names: unknown[]): string;
/** What makes a hint appear on hover. */
export function hintProps(hint: string | undefined): Record<string, string>;
