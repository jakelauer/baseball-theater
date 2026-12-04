import { TierFlags } from './tier-flags';

export interface SuperfanEntitlements extends TierFlags {
  isSuperfan: boolean;
}

// Example usage:
const superfanEntitlements: SuperfanEntitlements = {
  ...TierFlags.Patron,
  isSuperfan: true,
};