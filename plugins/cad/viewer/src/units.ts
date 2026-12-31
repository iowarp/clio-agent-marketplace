import { say } from './words';

/**
 * The unit lengths are read in. A STEP or a 3MF says its own, is brought to millimetres when it is
 * read, and can be shown in inches. An STL, OBJ, PLY or glTF says none, so none is made up.
 */
export type LengthUnit = 'mm' | 'in' | 'unitless';

export type StoredLengthUnit = 'mm' | 'in';

export const MM_PER_INCH = 25.4;

/** Whether a 3D file format declares its own length units (which the loader normalises to mm). */
export function formatHasDeclaredUnits(format: string): boolean {
  return format === 'step' || format === '3mf';
}

/** How many decimals a value gets: a size reads to the tenth, a measurement finer. */
export type LengthPrecision = 'size' | 'measure';

const DIGITS: Record<LengthUnit, Record<LengthPrecision, number>> = {
  mm: { size: 1, measure: 2 },
  in: { size: 2, measure: 3 },
  unitless: { size: 1, measure: 2 },
};

/** `value` in `unit`, as a number (only `'in'` converts from mm). */
export function lengthIn(value: number, unit: LengthUnit): number {
  return unit === 'in' ? value / MM_PER_INCH : value;
}

/** `value` in `unit` as digits only, never "-0.0". */
export function formatNumber(
  value: number,
  unit: LengthUnit,
  precision: LengthPrecision = 'measure',
): string {
  const digits = DIGITS[unit][precision];
  const text = lengthIn(value, unit).toFixed(digits);
  return /^-0\.?0*$/u.test(text) ? text.slice(1) : text;
}

/** A length with its unit: "12.35 mm", "0.486 in", or "12.35" when unitless. */
export function formatLength(
  value: number,
  unit: LengthUnit,
  precision: LengthPrecision = 'measure',
): string {
  const text = formatNumber(value, unit, precision);
  if (unit === 'unitless') return text;
  return unit === 'in' ? say('{value} in', { value: text }) : say('{value} mm', { value: text });
}

/** A box's extent along x, y and z: "63.0 × 20.0 × 24.0 mm" or "1.0 × 0.2 × 0.4" when unitless. */
export function formatBox(size: readonly [number, number, number], unit: LengthUnit): string {
  const [x, y, z] = size.map((value) => formatNumber(value, unit, 'size'));
  if (unit === 'unitless') return `${x} × ${y} × ${z}`;
  return unit === 'in'
    ? say('{x} × {y} × {z} in', { x, y, z })
    : say('{x} × {y} × {z} mm', { x, y, z });
}

/** An angle in degrees, to a tenth. */
export function formatAngle(degrees: number): string {
  const value = degrees.toFixed(1);
  return say('{value}°', { value });
}
