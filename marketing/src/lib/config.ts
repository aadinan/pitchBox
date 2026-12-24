const rawSupportPhone = import.meta.env.VITE_SUPPORT_PHONE || '+91 62820 69552';
const supportPhoneDigits = rawSupportPhone.replace(/\D/g, '') || '916282069552';
const rawApiBaseUrl = (import.meta.env.VITE_API_BASE_URL || 'https://api.boxmypitch.in').replace(/\/+$/, '');

export const SITE_CONFIG = {
  brandName: 'BoxMyPitch',
  legalName: 'Moosa Adnan, trading as BoxMyPitch',
  entityType: 'Individual / Sole Proprietorship',
  physicalAddress: 'Azad Nagar, Paivalike, Kasaragod, Kerala, India',
  supportEmail: 'support@boxmypitch.in',
  supportPhone: rawSupportPhone,
  supportPhoneDigits,
  telHref: `tel:+${supportPhoneDigits}`,
  whatsappBaseUrl: `https://wa.me/${supportPhoneDigits}`,
  demoWhatsappUrl: `https://wa.me/${supportPhoneDigits}?text=${encodeURIComponent(
    'Hi BoxMyPitch, I want to try the live WhatsApp demo and get CRM demo credentials'
  )}`,
  claimOfferWhatsappUrl: `https://wa.me/${supportPhoneDigits}?text=${encodeURIComponent(
    'Hi BoxMyPitch, I want to claim the Launch Offer (100 Free Bookings) for my turf.'
  )}`,
  instagramHandle: '@boxmypitch',
  instagramUrl: 'https://instagram.com/boxmypitch',
  apiBaseUrl: rawApiBaseUrl,
  appUrl: 'https://app.boxmypitch.in',
  siteUrl: 'https://boxmypitch.in',
  supportHours: '9:00 AM – 10:00 PM IST (Monday – Sunday)',
} as const;
