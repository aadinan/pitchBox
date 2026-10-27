# TurfBox Admin Crawl Specification

Generated from live crawl of `demo.turfbox.in/admin/`.

## dashboard.php — Dashboard - Box Cricket Manager
**Headers:** Box Cricket Manager, Dashboard, Dashboard, Get the app
**Table Columns:** [['Customer', 'Date', 'Slot', 'Ground', 'Total', 'Paid', 'Approval', 'By']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Got it, Back, Submit
**Forms:** [
  {
    "action": "",
    "method": "GET",
    "inputs": [],
    "selects": [
      {
        "name": "month",
        "options": [
          "October 2026",
          "September 2026",
          "August 2026",
          "July 2026",
          "June 2026",
          "May 2026",
          "April 2026",
          "March 2026",
          "February 2026",
          "January 2026"
        ]
      }
    ]
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## bookings.php — Booking List - Box Cricket Manager
**Headers:** Box Cricket Manager, Booking List, Booking List, Upcoming Sessions, Get the app
**Table Columns:** [['#', 'Customer', 'Mobile', 'Date', 'Slot', 'Total', 'Status', 'Actions']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Filters, Filter, Cancel, Delete, Close, Got it, Back
**Forms:** [
  {
    "action": "",
    "method": "GET",
    "inputs": [
      {
        "name": "date_from",
        "type": "date",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "date_to",
        "type": "date",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "ground",
        "options": [
          "All",
          "MCGA",
          "MCGB",
          "MCGC"
        ]
      },
      {
        "name": "status",
        "options": [
          "All",
          "Confirmed",
          "Pending Payment",
          "Cancelled"
        ]
      },
      {
        "name": "preset",
        "options": [
          "All Time",
          "Today",
          "Yesterday",
          "This Week",
          "Last Week",
          "Last 7 Days",
          "Last 15 Days",
          "This Month",
          "Last Month",
          "Last 30 Days"
        ]
      }
    ]
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## payments.php — Payments - Box Cricket Manager
**Headers:** Box Cricket Manager, Payments, Payments, Recent Payments, Get the app
**Table Columns:** [['#', 'Customer', 'Date', 'Slot', 'Ground', 'Total', 'Approval', 'Action']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Filters, Filter, Got it, Back, Submit
**Forms:** [
  {
    "action": "",
    "method": "GET",
    "inputs": [
      {
        "name": "date_from",
        "type": "date",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "date_to",
        "type": "date",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "ground",
        "options": [
          "All",
          "MCGA",
          "MCGB",
          "MCGC"
        ]
      },
      {
        "name": "mode",
        "options": [
          "All",
          "Cash",
          "Online",
          "Cash + Online",
          "Cash + Advance",
          "Online + Advance",
          "Cash + Online + Advance"
        ]
      },
      {
        "name": "approval",
        "options": [
          "All",
          "Pending",
          "Received",
          "Partial",
          "Approved",
          "Rejected"
        ]
      },
      {
        "name": "holding_user",
        "options": [
          "All",
          "admin",
          "Partner",
          "Staff"
        ]
      },
      {
        "name": "preset",
        "options": [
          "All Time",
          "Today",
          "Yesterday",
          "This Week",
          "Last Week",
          "Last 7 Days",
          "Last 15 Days",
          "This Month",
          "Last Month",
          "Last 30 Days"
        ]
      }
    ]
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## cash_handover.php — Cash Handover - Box Cricket Manager
**Headers:** Box Cricket Manager, Cash Handover, Cash Handover, Get the app
**Table Columns:** [['#', 'Amount', 'Date', 'To', 'Status', 'Notes', 'By', 'Actions']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Submit Handover, Cancel, Reject, Got it, Back, Submit
**Forms:** [
  {
    "action": "cash_handover.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "amount",
        "type": "number",
        "id": "amount",
        "placeholder": "0.00"
      },
      {
        "name": "date",
        "type": "date",
        "id": "date",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "handover_from",
        "options": [
          "Select who is handing over"
        ]
      },
      {
        "name": "handover_to",
        "options": [
          "Select who to hand over to"
        ]
      }
    ]
  },
  {
    "action": "",
    "method": "GET",
    "inputs": [
      {
        "name": "date_from",
        "type": "date",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "date_to",
        "type": "date",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "preset",
        "options": [
          "Last 7 Days",
          "Last 15 Days",
          "This Month",
          "Last 30 Days",
          "Custom"
        ]
      }
    ]
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## expenses.php — Expenses - Box Cricket Manager
**Headers:** Box Cricket Manager, Expenses, Expenses, Expense Records, Get the app
**Table Columns:** [['#', 'Title', 'Amount', 'Date', 'Attachment', 'By', 'Actions']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Filter, Got it, Back, Submit
**Forms:** [
  {
    "action": "",
    "method": "GET",
    "inputs": [
      {
        "name": "date_from",
        "type": "date",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "date_to",
        "type": "date",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "preset",
        "options": [
          "Last 7 Days",
          "Last 15 Days",
          "This Month",
          "Last 30 Days",
          "Custom Range"
        ]
      }
    ]
  },
  {
    "action": "",
    "method": "GET",
    "inputs": [
      {
        "name": "date_from",
        "type": "date",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "date_to",
        "type": "date",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "preset",
        "options": [
          "Last 7 Days",
          "Last 15 Days",
          "This Month",
          "Last 30 Days",
          "Custom Range"
        ]
      }
    ]
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## partner_profit.php — Partner Profit - Box Cricket Manager
**Headers:** Box Cricket Manager, Partner Profit, Partner Profit, Get the app
**Table Columns:** [['Partner', 'Share %', 'Revenue Share', 'Expense Share', 'Net Profit']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Apply Filter, Got it, Back, Submit
**Forms:** [
  {
    "action": "",
    "method": "GET",
    "inputs": [
      {
        "name": "date_from",
        "type": "date",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "date_to",
        "type": "date",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "preset",
        "options": [
          "Today",
          "Yesterday",
          "This Week",
          "Last Week",
          "Last 7 Days",
          "Last 15 Days",
          "This Month",
          "Last Month",
          "Last 30 Days",
          "Custom Range"
        ]
      }
    ]
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## reports.php — Reports - Box Cricket Manager
**Headers:** Box Cricket Manager, Reports, Reports, Get the app
**Table Columns:** [['Title', 'Amount', 'Date', 'Notes'], ['User Name', 'Cash Collected', 'Handover +/-', 'Net Cash', 'Online', 'Advance', 'Expenses', 'Total Holding'], ['ID', 'Date', 'Name', 'Reason']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Print, Apply, 5, Close, Got it, Back, Submit
**Forms:** [
  {
    "action": "",
    "method": "GET",
    "inputs": [
      {
        "name": "date_from",
        "type": "date",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "date_to",
        "type": "date",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "preset",
        "options": [
          "Today",
          "Yesterday",
          "This Week",
          "Last Week",
          "Last 7 Days",
          "Last 15 Days",
          "This Month",
          "Last Month",
          "Last 30 Days",
          "Custom Range"
        ]
      }
    ]
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## coupons.php — Coupon Management - Box Cricket Manager
**Headers:** Box Cricket Manager, Coupon Management, Coupon Management, Get the app
**Table Columns:** [['Code', 'Discount (%)', 'Status', 'Expiry Time', 'Created At', 'Actions']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Add Coupon, Edit, Pause, Delete, Cancel, Create Coupon, Save Changes
**Forms:** [
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "code",
        "type": "text",
        "id": "",
        "placeholder": "e.g. SUMMER50"
      },
      {
        "name": "discount_pct",
        "type": "number",
        "id": "",
        "placeholder": "e.g. 10"
      },
      {
        "name": "expires_at",
        "type": "datetime-local",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "code",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "discount_pct",
        "type": "number",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "expires_at",
        "type": "datetime-local",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "name",
        "type": "text",
        "id": "",
        "placeholder": "e.g. Weekend Bundle"
      },
      {
        "name": "start_time",
        "type": "time",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "end_time",
        "type": "time",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "pay_hours",
        "type": "number",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "free_hours",
        "type": "number",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "priority",
        "type": "number",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "valid_from",
        "type": "date",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "valid_to",
        "type": "date",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "stack_with_coupon",
        "type": "checkbox",
        "id": "stack0",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "start_dow",
        "options": [
          "Monday",
          "Tuesday",
          "Wednesday",
          "Thursday",
          "Friday",
          "Saturday",
          "Sunday"
        ]
      },
      {
        "name": "end_dow",
        "options": [
          "Monday",
          "Tuesday",
          "Wednesday",
          "Thursday",
          "Friday",
          "Saturday",
          "Sunday"
        ]
      },
      {
        "name": "ground",
        "options": [
          "All grounds"
        ]
      },
      {
        "name": "status",
        "options": [
          "Active",
          "Inactive"
        ]
      }
    ]
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## users.php — User Management - Box Cricket Manager
**Headers:** Box Cricket Manager, User Management, User Management, Get the app
**Table Columns:** [['Name', 'Contact', 'Role', 'Status', 'Actions']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Add User, Filter, Edit, Password, All, Cancel, Create User
**Forms:** [
  {
    "action": "",
    "method": "GET",
    "inputs": [
      {
        "name": "q",
        "type": "text",
        "id": "",
        "placeholder": "Name, email or mobile"
      }
    ],
    "selects": [
      {
        "name": "role",
        "options": [
          "All",
          "Admin",
          "Partner",
          "Staff",
          "Academic Admin",
          "Academic Staff"
        ]
      },
      {
        "name": "status",
        "options": [
          "All",
          "Active",
          "Inactive"
        ]
      }
    ]
  },
  {
    "action": "users.php?action=create",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "name",
        "type": "text",
        "id": "",
        "placeholder": "Enter full name"
      },
      {
        "name": "email",
        "type": "email",
        "id": "",
        "placeholder": "user@example.com"
      },
      {
        "name": "mobile",
        "type": "text",
        "id": "",
        "placeholder": "e.g. 9876543210"
      },
      {
        "name": "password",
        "type": "password",
        "id": "",
        "placeholder": "Min 6 characters"
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_dashboard",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_booking_dashboard",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_booking_calendar",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_payments",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_payment_add",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_cash_handover",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_daily_book",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_bookings",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_booking_revenue",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_expenses",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_expense_add",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_reports",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_partner_profit",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_growth_insights",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_academic_dashboard",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_academic_students",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_academic_student_delete",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_academic_payments",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_academic_student_report",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_academic_reports",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_academic_sports",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_academic_coaches",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_academic_inventory",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_academic_inventory_issue",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_academic_attendance",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_academic_attendance_reports",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_ground_settings",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_system_settings",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_system_cache",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_users",
        "placeholder": ""
      },
      {
        "name": "permissions[]",
        "type": "checkbox",
        "id": "p_c_activity_logs",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "role",
        "options": [
          "Admin",
          "Partner",
          "Staff",
          "Academic Admin",
          "Academic Staff"
        ]
      }
    ]
  },
  {
    "action": "users.php?action=reset_password&id=13",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "new_password",
        "type": "password",
        "id": "",
        "placeholder": "New password (min 6 chars)"
      }
    ],
    "selects": []
  },
  {
    "action": "users.php?action=update_user&id=13",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "edit_name",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "edit_mobile",
        "type": "text",
        "id": "",
        "placeholder": "e.g. 9876543210"
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_dashboard",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_booking_dashboard",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_booking_calendar",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_payments",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_payment_add",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_cash_handover",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_daily_book",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_bookings",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_booking_revenue",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_expenses",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_expense_add",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_reports",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_partner_profit",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_growth_insights",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_academic_dashboard",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_academic_students",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_academic_student_delete",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_academic_payments",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_academic_student_report",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_academic_reports",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_academic_sports",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_academic_coaches",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_academic_inventory",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_academic_inventory_issue",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_academic_attendance",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_academic_attendance_reports",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_ground_settings",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_system_settings",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_system_cache",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_users",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_13_activity_logs",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "edit_role",
        "options": [
          "Admin",
          "Partner",
          "Staff",
          "Academic Admin",
          "Academic Staff"
        ]
      },
      {
        "name": "edit_status",
        "options": [
          "Active",
          "Inactive"
        ]
      }
    ]
  },
  {
    "action": "users.php?action=reset_password&id=1",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "new_password",
        "type": "password",
        "id": "",
        "placeholder": "New password (min 6 chars)"
      }
    ],
    "selects": []
  },
  {
    "action": "users.php?action=update_user&id=1",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "edit_name",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "edit_mobile",
        "type": "text",
        "id": "",
        "placeholder": "e.g. 9876543210"
      },
      {
        "name": "edit_role",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "edit_status",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_dashboard",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_booking_dashboard",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_booking_calendar",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_payments",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_payment_add",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_cash_handover",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_daily_book",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_bookings",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_booking_revenue",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_expenses",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_expense_add",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_reports",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_partner_profit",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_growth_insights",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_academic_dashboard",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_academic_students",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_academic_student_delete",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_academic_payments",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_academic_student_report",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_academic_reports",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_academic_sports",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_academic_coaches",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_academic_inventory",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_academic_inventory_issue",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_academic_attendance",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_academic_attendance_reports",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_ground_settings",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_system_settings",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_system_cache",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_users",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_1_activity_logs",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "edit_role",
        "options": [
          "Admin",
          "Partner",
          "Staff",
          "Academic Admin",
          "Academic Staff"
        ]
      },
      {
        "name": "edit_status",
        "options": [
          "Active",
          "Inactive"
        ]
      }
    ]
  },
  {
    "action": "users.php?action=reset_password&id=10",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "new_password",
        "type": "password",
        "id": "",
        "placeholder": "New password (min 6 chars)"
      }
    ],
    "selects": []
  },
  {
    "action": "users.php?action=update_user&id=10",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "edit_name",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "edit_mobile",
        "type": "text",
        "id": "",
        "placeholder": "e.g. 9876543210"
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_dashboard",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_booking_dashboard",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_booking_calendar",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_payments",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_payment_add",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_cash_handover",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_daily_book",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_bookings",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_booking_revenue",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_expenses",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_expense_add",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_reports",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_partner_profit",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_growth_insights",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_academic_dashboard",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_academic_students",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_academic_student_delete",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_academic_payments",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_academic_student_report",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_academic_reports",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_academic_sports",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_academic_coaches",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_academic_inventory",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_academic_inventory_issue",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_academic_attendance",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_academic_attendance_reports",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_ground_settings",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_system_settings",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_system_cache",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_users",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_10_activity_logs",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "edit_role",
        "options": [
          "Admin",
          "Partner",
          "Staff",
          "Academic Admin",
          "Academic Staff"
        ]
      },
      {
        "name": "edit_status",
        "options": [
          "Active",
          "Inactive"
        ]
      }
    ]
  },
  {
    "action": "users.php?action=reset_password&id=11",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "new_password",
        "type": "password",
        "id": "",
        "placeholder": "New password (min 6 chars)"
      }
    ],
    "selects": []
  },
  {
    "action": "users.php?action=update_user&id=11",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "edit_name",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "edit_mobile",
        "type": "text",
        "id": "",
        "placeholder": "e.g. 9876543210"
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_dashboard",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_booking_dashboard",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_booking_calendar",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_payments",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_payment_add",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_cash_handover",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_daily_book",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_bookings",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_booking_revenue",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_expenses",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_expense_add",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_reports",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_partner_profit",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_growth_insights",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_academic_dashboard",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_academic_students",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_academic_student_delete",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_academic_payments",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_academic_student_report",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_academic_reports",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_academic_sports",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_academic_coaches",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_academic_inventory",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_academic_inventory_issue",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_academic_attendance",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_academic_attendance_reports",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_ground_settings",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_system_settings",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_system_cache",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_users",
        "placeholder": ""
      },
      {
        "name": "edit_permissions[]",
        "type": "checkbox",
        "id": "p_e_11_activity_logs",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "edit_role",
        "options": [
          "Admin",
          "Partner",
          "Staff",
          "Academic Admin",
          "Academic Staff"
        ]
      },
      {
        "name": "edit_status",
        "options": [
          "Active",
          "Inactive"
        ]
      }
    ]
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## payment_add.php — Offline Payment - Box Cricket Manager
**Headers:** Box Cricket Manager, Offline Payment, Offline Payment, Get the app
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Add Item, Save Payment, Got it, Back, Submit
**Forms:** [
  {
    "action": "payment_add.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "customer_name",
        "type": "text",
        "id": "customer_name",
        "placeholder": "Enter customer name"
      },
      {
        "name": "date",
        "type": "date",
        "id": "date",
        "placeholder": ""
      },
      {
        "name": "total_amount",
        "type": "number",
        "id": "total_amount",
        "placeholder": "0.00"
      },
      {
        "name": "cash_amount",
        "type": "number",
        "id": "cash_amount",
        "placeholder": "0.00"
      },
      {
        "name": "online_amount",
        "type": "number",
        "id": "online_amount",
        "placeholder": "0.00"
      },
      {
        "name": "advance_amount",
        "type": "number",
        "id": "advance_amount",
        "placeholder": "0.00"
      }
    ],
    "selects": [
      {
        "name": "ground",
        "options": [
          "Select",
          "MCGA",
          "MCGB",
          "MCGC"
        ]
      },
      {
        "name": "start_time",
        "options": [
          "Select",
          "12:00 AM",
          "12:30 AM",
          "01:00 AM",
          "01:30 AM",
          "02:00 AM",
          "02:30 AM",
          "03:00 AM",
          "03:30 AM",
          "04:00 AM"
        ]
      },
      {
        "name": "end_time",
        "options": [
          "Select",
          "12:00 AM",
          "12:30 AM",
          "01:00 AM",
          "01:30 AM",
          "02:00 AM",
          "02:30 AM",
          "03:00 AM",
          "03:30 AM",
          "04:00 AM"
        ]
      },
      {
        "name": "payment_mode",
        "options": [
          "Select Payment Mode",
          "Cash",
          "Online",
          "Cash + Online",
          "Cash + Advance",
          "Online + Advance",
          "Cash + Online + Advance"
        ]
      },
      {
        "name": "cash_receiver_id",
        "options": [
          "Select Receiver",
          "admin",
          "Partner",
          "Staff",
          "System Admin"
        ]
      },
      {
        "name": "online_receiver_id",
        "options": [
          "Select Receiver",
          "admin",
          "Partner",
          "Staff",
          "System Admin"
        ]
      },
      {
        "name": "advance_receiver_id",
        "options": [
          "Select Receiver",
          "admin",
          "Partner",
          "Staff",
          "System Admin"
        ]
      }
    ]
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## booking_dashboard.php — Booking Dashboard - Box Cricket Manager
**Headers:** Box Cricket Manager, Booking Dashboard, Booking Dashboard, Get the app
**Table Columns:** [['Date', 'Time', 'Ground', 'Customer', 'Price'], ['Date', 'Time', 'Ground', 'Customer', 'Price']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Got it, Back, Submit
**Forms:** [
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## booking_v2.php — Booking Calendar - Box Cricket Manager
**Headers:** Box Cricket Manager, Booking Calendar, Booking Calendar, Get the app
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, MCGA, MCGB, MCGC, Reset, Create Booking, Slots Selected
            Proceed to Book, Got it
**Forms:** [
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "ground",
        "type": "hidden",
        "id": "fieldGround",
        "placeholder": ""
      },
      {
        "name": "date",
        "type": "hidden",
        "id": "fieldDate",
        "placeholder": ""
      },
      {
        "name": "customer_name",
        "type": "text",
        "id": "fieldCustomerName",
        "placeholder": "Full Name"
      },
      {
        "name": "mobile",
        "type": "tel",
        "id": "fieldMobile",
        "placeholder": "9876543210"
      },
      {
        "name": "price_per_hour",
        "type": "number",
        "id": "fieldPrice",
        "placeholder": ""
      },
      {
        "name": "discount",
        "type": "number",
        "id": "fieldDisc",
        "placeholder": ""
      },
      {
        "name": "advance_amount",
        "type": "number",
        "id": "fieldAdv",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "start_time",
        "options": [
          "Select",
          "12:00 AM",
          "12:30 AM",
          "01:00 AM",
          "01:30 AM",
          "02:00 AM",
          "02:30 AM",
          "03:00 AM",
          "03:30 AM",
          "04:00 AM"
        ]
      },
      {
        "name": "end_time",
        "options": [
          "Select",
          "12:00 AM",
          "12:30 AM",
          "01:00 AM",
          "01:30 AM",
          "02:00 AM",
          "02:30 AM",
          "03:00 AM",
          "03:30 AM",
          "04:00 AM"
        ]
      }
    ]
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "ground",
        "type": "hidden",
        "id": "mFieldGround",
        "placeholder": ""
      },
      {
        "name": "date",
        "type": "hidden",
        "id": "mFieldDate",
        "placeholder": ""
      },
      {
        "name": "customer_name",
        "type": "text",
        "id": "mFieldCustomerName",
        "placeholder": "Full Name"
      },
      {
        "name": "mobile",
        "type": "tel",
        "id": "mFieldMobile",
        "placeholder": "9876543210"
      },
      {
        "name": "price_per_hour",
        "type": "number",
        "id": "mFieldPrice",
        "placeholder": ""
      },
      {
        "name": "discount",
        "type": "number",
        "id": "mFieldDisc",
        "placeholder": ""
      },
      {
        "name": "advance_amount",
        "type": "number",
        "id": "mFieldAdv",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "start_time",
        "options": [
          "Select",
          "12:00 AM",
          "12:30 AM",
          "01:00 AM",
          "01:30 AM",
          "02:00 AM",
          "02:30 AM",
          "03:00 AM",
          "03:30 AM",
          "04:00 AM"
        ]
      },
      {
        "name": "end_time",
        "options": [
          "Select",
          "12:00 AM",
          "12:30 AM",
          "01:00 AM",
          "01:30 AM",
          "02:00 AM",
          "02:30 AM",
          "03:00 AM",
          "03:30 AM",
          "04:00 AM"
        ]
      }
    ]
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## bulk_slot_rules.php — Bulk Slot Actions - Box Cricket Manager
**Headers:** Box Cricket Manager, Bulk Slot Actions, Bulk Slot Actions, Bulk Slot Actions, Get the app
**Table Columns:** [['Ground', 'Dates', 'Days', 'Time', 'Type', 'Customer / Reason', 'Actions']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Got it, Back, Submit
**Forms:** [
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## daily_book.php — Master Daily Register - Box Cricket Manager
**Headers:** Box Cricket Manager, Master Daily Register, Master Daily Register, Master Daily Register, MCGA, MCGB, MCGC, ACADEMIC (COACHING), Get the app
**Table Columns:** [['Sr', 'Date', 'Particulars', 'Timing', 'Cash (₹)', 'Online (₹)', 'Advance (₹)', 'Received By'], ['Sr', 'Date', 'Particulars', 'Timing', 'Cash (₹)', 'Online (₹)', 'Advance (₹)', 'Received By'], ['Sr', 'Date', 'Particulars', 'Timing', 'Cash (₹)', 'Online (₹)', 'Advance (₹)', 'Received By'], ['Sr', 'Date', 'Particulars', 'Timing', 'Cash (₹)', 'Online (₹)', 'Advance (₹)', 'Received By'], ['Staff Name', 'Cash (₹)', 'Online (₹)', 'Advance (₹)', 'Total (₹)']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Print, Apply, Got it, Back, Submit
**Forms:** [
  {
    "action": "",
    "method": "GET",
    "inputs": [
      {
        "name": "date_from",
        "type": "date",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "date_to",
        "type": "date",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "preset",
        "options": [
          "Today",
          "Yesterday",
          "This Week",
          "Last Week",
          "Last 7 Days",
          "Last 15 Days",
          "This Month",
          "Last Month",
          "Last 30 Days",
          "Custom Range"
        ]
      },
      {
        "name": "user_id",
        "options": [
          "All Users",
          "admin",
          "Partner",
          "Staff",
          "System Admin",
          "System Admin"
        ]
      }
    ]
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## growth_insights.php — Growth Insights - Box Cricket Manager
**Headers:** Box Cricket Manager, Growth Insights, Growth Insights, Promotion opportunity, Smart Recommendations, Revenue Intelligence, Occupancy Intelligence, Customer Intelligence, Marketing Intelligence, Dynamic Pricing Suggestions, Promotion Opportunities, Capacity Opportunities, Forecasting, Get the app
**Table Columns:** [['Customer', 'Sessions', 'Revenue'], ['Customer', 'Last booking', 'Lifetime']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Apply, Overview, Revenue, Occupancy, Customers, Marketing, Forecasting
**Forms:** [
  {
    "action": "",
    "method": "GET",
    "inputs": [
      {
        "name": "date_from",
        "type": "date",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "date_to",
        "type": "date",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "preset",
        "options": [
          "Today",
          "Yesterday",
          "This Week",
          "Last Week",
          "Last 7 Days",
          "Last 15 Days",
          "This Month",
          "Last Month",
          "Last 30 Days",
          "Custom Range"
        ]
      },
      {
        "name": "ground",
        "options": [
          "All grounds",
          "MCGA",
          "MCGB",
          "MCGC"
        ]
      }
    ]
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## academic_dashboard.php — Academic Dashboard - Box Cricket Manager
**Headers:** Box Cricket Manager, Academic Dashboard, 100%, Good Evening, admin 👋, 0%, Get the app
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Financials Dashboard, Attendance Dashboard, Got it, Back, Submit
**Forms:** [
  {
    "action": "academic_dashboard.php",
    "method": "GET",
    "inputs": [],
    "selects": [
      {
        "name": "month",
        "options": [
          "October 2026",
          "September 2026",
          "August 2026",
          "July 2026",
          "June 2026",
          "May 2026",
          "April 2026",
          "March 2026",
          "February 2026",
          "January 2026"
        ]
      }
    ]
  },
  {
    "action": "../booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## academic_students.php — Academic Students - Box Cricket Manager
**Headers:** Box Cricket Manager, Academic Students, Academic Students, Get the app
**Table Columns:** [['Date', 'Month', 'Amount', 'Mode']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Filters, Add Student, Delete Student, Cancel, Save Changes, Got it, Back
**Forms:** [
  {
    "action": "",
    "method": "GET",
    "inputs": [
      {
        "name": "search",
        "type": "text",
        "id": "",
        "placeholder": "Name or ID (e.g. FB034)..."
      }
    ],
    "selects": [
      {
        "name": "sport_id",
        "options": [
          "All"
        ]
      },
      {
        "name": "coach_id",
        "options": [
          "All"
        ]
      },
      {
        "name": "batch_timing",
        "options": [
          "All",
          "Evening",
          "Morning"
        ]
      },
      {
        "name": "fee_cycle",
        "options": [
          "All Cycles",
          "Every 1st",
          "Every 15th"
        ]
      },
      {
        "name": "status",
        "options": [
          "All",
          "Active",
          "Inactive"
        ]
      }
    ]
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "stu_id",
        "placeholder": ""
      },
      {
        "name": "collect_reg_now",
        "type": "hidden",
        "id": "collect_reg_now",
        "placeholder": ""
      },
      {
        "name": "reg_payment_mode",
        "type": "hidden",
        "id": "reg_payment_mode",
        "placeholder": ""
      },
      {
        "name": "name",
        "type": "text",
        "id": "stu_name",
        "placeholder": ""
      },
      {
        "name": "dob",
        "type": "date",
        "id": "stu_dob",
        "placeholder": ""
      },
      {
        "name": "admission_date",
        "type": "date",
        "id": "stu_date",
        "placeholder": ""
      },
      {
        "name": "monthly_fee",
        "type": "number",
        "id": "stu_fee",
        "placeholder": ""
      },
      {
        "name": "collect_reg_now",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "registration_fee",
        "type": "number",
        "id": "stu_registration_fee",
        "placeholder": ""
      },
      {
        "name": "parent_name",
        "type": "text",
        "id": "stu_parent_name",
        "placeholder": "Father or Mother"
      },
      {
        "name": "parent_mobile",
        "type": "text",
        "id": "stu_parent_mobile",
        "placeholder": "WhatsApp Number"
      },
      {
        "name": "reactivation_date",
        "type": "date",
        "id": "stu_reactivation_date",
        "placeholder": ""
      },
      {
        "name": "inactive_date",
        "type": "date",
        "id": "stu_inactive_date",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "sport_id",
        "options": [
          "Select Sport"
        ]
      },
      {
        "name": "coach_id",
        "options": [
          "No Coach"
        ]
      },
      {
        "name": "batch_timing",
        "options": [
          "Select",
          "Evening",
          "Morning"
        ]
      },
      {
        "name": "fee_cycle",
        "options": [
          "Every 1st",
          "Every 15th"
        ]
      },
      {
        "name": "joining_fee_mode",
        "options": [
          "Full Month Fee",
          "Pro-Rated Fee (Auto)",
          "Waive Joining Month (\u20b90)"
        ]
      },
      {
        "name": "reg_payment_mode",
        "options": [
          "Cash",
          "Online"
        ]
      },
      {
        "name": "status",
        "options": [
          "Active",
          "Inactive"
        ]
      }
    ]
  },
  {
    "action": "../booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## academic_attendance.php — Academic Attendance - Box Cricket Manager
**Headers:** Box Cricket Manager, Academic Attendance, Academic Attendance, Get the app
**Table Columns:** [['Date', 'Changer', 'Original', 'New', 'Timestamp']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Mark Single, Bulk Attendance, Present, Absent, Leave, Holiday, Add Remark
**Forms:** [
  {
    "action": "academic_attendance.php",
    "method": "GET",
    "inputs": [
      {
        "name": "tab",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "date",
        "type": "date",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "sport_id",
        "options": [
          "All Sports / Select Sport"
        ]
      },
      {
        "name": "coach_id",
        "options": [
          "All Coaches / Select Coach",
          "No Coach"
        ]
      },
      {
        "name": "batch_timing",
        "options": [
          "All Batches / Select Batch",
          "Evening",
          "Morning"
        ]
      }
    ]
  },
  {
    "action": "../booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## academic_attendance_reports.php — Academic Attendance Reports - Box Cricket Manager
**Headers:** Box Cricket Manager, Academic Attendance Reports, Academic Attendance Reports, Get the app
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Apply Filters, Got it, Back, Submit
**Forms:** [
  {
    "action": "",
    "method": "GET",
    "inputs": [],
    "selects": [
      {
        "name": "year",
        "options": [
          "2024",
          "2025",
          "2026",
          "2027"
        ]
      },
      {
        "name": "month",
        "options": [
          "January",
          "February",
          "March",
          "April",
          "May",
          "June",
          "July",
          "August",
          "September",
          "October"
        ]
      },
      {
        "name": "sport_id",
        "options": [
          "All"
        ]
      },
      {
        "name": "coach_id",
        "options": [
          "All",
          "No Coach"
        ]
      },
      {
        "name": "batch_timing",
        "options": [
          "All",
          "Evening",
          "Morning"
        ]
      },
      {
        "name": "student_id",
        "options": [
          "All Students"
        ]
      },
      {
        "name": "status",
        "options": [
          "All Statuses",
          "Present",
          "Absent",
          "Leave",
          "Holiday"
        ]
      }
    ]
  },
  {
    "action": "../booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## academic_coach_attendance.php — Coach Attendance - Box Cricket Manager
**Headers:** Box Cricket Manager, Coach Attendance, Coach Attendance, Get the app
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Daily Roll-Call, Attendance Reports, Apply, Got it, Back, Submit
**Forms:** [
  {
    "action": "academic_coach_attendance.php",
    "method": "GET",
    "inputs": [
      {
        "name": "view",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "date",
        "type": "date",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "",
        "type": "text",
        "id": "coachSearchInput",
        "placeholder": "Type coach name..."
      }
    ],
    "selects": [
      {
        "name": "sport_id",
        "options": [
          "All Sports / Select Sport"
        ]
      }
    ]
  },
  {
    "action": "../booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## academic_payments.php — Academic Fees & Payments - Box Cricket Manager
**Headers:** Box Cricket Manager, Academic Fees & Payments, Academic Fees &amp; Payments, Get the app
**Table Columns:** [['Billing Month', 'Settled Fee']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Filters, Filter, Record Payment, + Advance Payment, Cancel, Save Payment, Close
**Forms:** [
  {
    "action": "",
    "method": "GET",
    "inputs": [
      {
        "name": "payment_month",
        "type": "month",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "student_id",
        "options": [
          "All Students"
        ]
      }
    ]
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "discount_amount",
        "type": "number",
        "id": "discount_amount",
        "placeholder": "0"
      },
      {
        "name": "amount",
        "type": "number",
        "id": "amount",
        "placeholder": ""
      },
      {
        "name": "payment_date",
        "type": "date",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "student_id",
        "options": [
          "Select Student"
        ]
      },
      {
        "name": "payment_mode",
        "options": [
          "Cash",
          "Online",
          "Adjustment/Waiver"
        ]
      },
      {
        "name": "collected_by",
        "options": [
          "Select User..."
        ]
      }
    ]
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "edit_id",
        "placeholder": ""
      },
      {
        "name": "amount",
        "type": "number",
        "id": "edit_amount",
        "placeholder": ""
      },
      {
        "name": "payment_month",
        "type": "month",
        "id": "edit_payment_month",
        "placeholder": ""
      },
      {
        "name": "payment_date",
        "type": "date",
        "id": "edit_payment_date",
        "placeholder": ""
      },
      {
        "name": "discount_amount",
        "type": "number",
        "id": "edit_discount_amount",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "student_id",
        "options": [
          "Select Student"
        ]
      },
      {
        "name": "payment_mode",
        "options": [
          "Cash",
          "Online",
          "Adjustment/Waiver"
        ]
      },
      {
        "name": "collected_by",
        "options": [
          "Select User..."
        ]
      }
    ]
  },
  {
    "action": "../booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## academic_reports.php — Academic Reports - Box Cricket Manager
**Headers:** Box Cricket Manager, Academic Reports, Academic Reports, Get the app
**Table Columns:** [['Coach', 'Sport', 'Share %', 'Students', 'Fees Collected', 'Coach Earn', 'Owner Earn'], ['Student', 'Sport/Batch', 'Expected', 'Pending'], ['Student', 'Sport', 'Batch', 'Lifetime Paid'], ['Month', 'Paying Students', 'Discounts Given', 'Net Cash/Online Received', 'Gross Revenue Settled']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Apply, Print Report, Got it, Back, Submit
**Forms:** [
  {
    "action": "",
    "method": "GET",
    "inputs": [
      {
        "name": "date_from",
        "type": "date",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "date_to",
        "type": "date",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "preset",
        "options": [
          "Today",
          "Yesterday",
          "This Week",
          "Last Week",
          "Last 7 Days",
          "Last 15 Days",
          "This Month",
          "Last Month",
          "Last 30 Days",
          "Custom Range"
        ]
      }
    ]
  },
  {
    "action": "../booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## academic_sports.php — Academic Sports - Box Cricket Manager
**Headers:** Box Cricket Manager, Academic Sports, Academic Sports, Get the app
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Add New Sport, Delete Sport, Cancel, Save Sport, Got it, Back, Submit
**Forms:** [
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "sport_id",
        "placeholder": ""
      },
      {
        "name": "name",
        "type": "text",
        "id": "sport_name",
        "placeholder": "e.g. Cricket, Basketball"
      }
    ],
    "selects": [
      {
        "name": "status",
        "options": [
          "Active",
          "Inactive"
        ]
      }
    ]
  },
  {
    "action": "../booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## academic_coaches.php — Academic Coaches - Box Cricket Manager
**Headers:** Box Cricket Manager, Academic Coaches, Academic Coaches, Get the app
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Add New Coach, Delete Coach, Cancel, Save Coach, Got it, Back, Submit
**Forms:** [
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "coach_id",
        "placeholder": ""
      },
      {
        "name": "name",
        "type": "text",
        "id": "coach_name",
        "placeholder": "Enter name"
      },
      {
        "name": "revenue_share_pct",
        "type": "number",
        "id": "coach_share",
        "placeholder": ""
      },
      {
        "name": "phone",
        "type": "text",
        "id": "coach_phone",
        "placeholder": "Phone number"
      },
      {
        "name": "email",
        "type": "email",
        "id": "coach_email",
        "placeholder": "Email (optional)"
      }
    ],
    "selects": [
      {
        "name": "sport_id",
        "options": [
          "Select Sport"
        ]
      },
      {
        "name": "status",
        "options": [
          "Active",
          "Inactive"
        ]
      }
    ]
  },
  {
    "action": "../booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## academic_batches.php — Academic Batches - Box Cricket Manager
**Headers:** Box Cricket Manager, Academic Batches, Academic Batches, Get the app
**Table Columns:** [['#', 'Batch Name', 'Timing Details', 'Status', 'Actions']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Add New Batch, Edit Batch, Delete, Delete Batch, Cancel, Save Changes, Got it
**Forms:** [
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "batch_id",
        "placeholder": ""
      },
      {
        "name": "name",
        "type": "text",
        "id": "batch_name",
        "placeholder": "e.g. Morning 7-8 AM, Weekend Special"
      },
      {
        "name": "timing",
        "type": "text",
        "id": "batch_timing",
        "placeholder": "e.g. Mon, Wed, Fri (7:00 AM - 8:00 AM)"
      }
    ],
    "selects": [
      {
        "name": "status",
        "options": [
          "Active",
          "Inactive"
        ]
      }
    ]
  },
  {
    "action": "../booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## academic_inventory_issue.php — Issue Items - Box Cricket Manager
**Headers:** Box Cricket Manager, Issue Items, Issue Items, Get the app
**Table Columns:** [['Student', 'Item Details', 'Qty', 'Date', 'Actions']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Issue Item, Got it, Back, Submit
**Forms:** [
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "issued_at",
        "type": "date",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "quantity",
        "type": "number",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "inventory_id",
        "options": [
          "-- Choose Item --"
        ]
      },
      {
        "name": "student_id",
        "options": [
          "-- Choose Student --"
        ]
      }
    ]
  },
  {
    "action": "../booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## academic_inventory.php — Inventory Management - Box Cricket Manager
**Headers:** Box Cricket Manager, Inventory Management, Inventory Management, Get the app
**Table Columns:** [['Item Name & SKU', 'Category', 'Total Stock', 'In Hand', 'Issued', 'Actions']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Add New Item, Filter, Cancel, Add Item, Got it, Back, Submit
**Forms:** [
  {
    "action": "",
    "method": "GET",
    "inputs": [
      {
        "name": "search",
        "type": "text",
        "id": "",
        "placeholder": "Search by Name or SKU..."
      }
    ],
    "selects": [
      {
        "name": "sport_id",
        "options": [
          "All Sports / Categories"
        ]
      }
    ]
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "item_name",
        "type": "text",
        "id": "",
        "placeholder": "e.g. Cricket Bat - English Willow"
      },
      {
        "name": "sku",
        "type": "text",
        "id": "",
        "placeholder": "e.g. CRIC-BAT-001"
      },
      {
        "name": "total_stock",
        "type": "number",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "sport_id",
        "options": [
          "Select Sport"
        ]
      }
    ]
  },
  {
    "action": "../booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## academic_inventory_reports.php — Inventory Reports - Box Cricket Manager
**Headers:** Box Cricket Manager, Inventory Reports, Inventory Reports, Get the app
**Table Columns:** [['Date', 'Recipient / Customer', 'Item Details', 'Qty', 'Usage Type', 'Sport']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Filter, Got it, Back, Submit
**Forms:** [
  {
    "action": "",
    "method": "GET",
    "inputs": [],
    "selects": [
      {
        "name": "student_id",
        "options": [
          "Filter by Student..."
        ]
      },
      {
        "name": "sport_id",
        "options": [
          "Filter by Sport/Category..."
        ]
      },
      {
        "name": "usage_type",
        "options": [
          "All Usage Types",
          "Student Issue",
          "Booking / Payment"
        ]
      }
    ]
  },
  {
    "action": "../booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## system_settings.php — System Settings - Box Cricket Manager
**Headers:** Box Cricket Manager, System Settings, System Settings, Get the app
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Save Branding, Got it, Back, Submit
**Forms:** [
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "app_name",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "short_name",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "company_name",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "wa_template_name",
        "type": "text",
        "id": "",
        "placeholder": "e.g. \ud83c\udfcf MCG"
      },
      {
        "name": "header_tagline",
        "type": "text",
        "id": "",
        "placeholder": "e.g. Professional Turf Booking"
      },
      {
        "name": "footer_tagline",
        "type": "text",
        "id": "",
        "placeholder": "e.g. Quick & Easy Box Cricket Reservations"
      },
      {
        "name": "hero_title",
        "type": "text",
        "id": "",
        "placeholder": "e.g. Book Your Game \ud83c\udfcf"
      },
      {
        "name": "hero_image_file",
        "type": "file",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "logo_file",
        "type": "file",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "favicon_file",
        "type": "file",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "footer_text",
        "type": "text",
        "id": "",
        "placeholder": "Optional footer line"
      }
    ],
    "selects": []
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## ground_settings.php — Ground Management - Box Cricket Manager
**Headers:** Box Cricket Manager, Ground Management, Ground Management, Get the app
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Add New Ground, Edit, Cancel, Save Changes, Create Ground, Got it, Back
**Forms:** [
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "ground_name",
        "type": "text",
        "id": "",
        "placeholder": "e.g. Madhav Turf A"
      },
      {
        "name": "short_code",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "google_maps_link",
        "type": "text",
        "id": "",
        "placeholder": "URL to location"
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "ground_image",
        "type": "file",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "price_per_hour",
        "type": "number",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "day_price",
        "type": "number",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "night_price",
        "type": "number",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "weekend_day_price",
        "type": "number",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "weekend_night_price",
        "type": "number",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "day_start_time",
        "type": "time",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "day_end_time",
        "type": "time",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "",
        "type": "checkbox",
        "id": "is24h_1",
        "placeholder": ""
      },
      {
        "name": "booking_start_time",
        "type": "time",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "booking_end_time",
        "type": "time",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "ground_name",
        "type": "text",
        "id": "",
        "placeholder": "e.g. Madhav Turf A"
      },
      {
        "name": "short_code",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "google_maps_link",
        "type": "text",
        "id": "",
        "placeholder": "URL to location"
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "ground_image",
        "type": "file",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "price_per_hour",
        "type": "number",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "day_price",
        "type": "number",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "night_price",
        "type": "number",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "weekend_day_price",
        "type": "number",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "weekend_night_price",
        "type": "number",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "day_start_time",
        "type": "time",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "day_end_time",
        "type": "time",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "",
        "type": "checkbox",
        "id": "is24h_3",
        "placeholder": ""
      },
      {
        "name": "booking_start_time",
        "type": "time",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "booking_end_time",
        "type": "time",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "ground_name",
        "type": "text",
        "id": "",
        "placeholder": "e.g. Madhav Turf A"
      },
      {
        "name": "short_code",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "google_maps_link",
        "type": "text",
        "id": "",
        "placeholder": "URL to location"
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "ground_image",
        "type": "file",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "price_per_hour",
        "type": "number",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "day_price",
        "type": "number",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "night_price",
        "type": "number",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "weekend_day_price",
        "type": "number",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "weekend_night_price",
        "type": "number",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "day_start_time",
        "type": "time",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "day_end_time",
        "type": "time",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "",
        "type": "checkbox",
        "id": "is24h_6",
        "placeholder": ""
      },
      {
        "name": "booking_start_time",
        "type": "time",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "booking_end_time",
        "type": "time",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "ground_name",
        "type": "text",
        "id": "",
        "placeholder": "e.g. Madhav Turf A"
      },
      {
        "name": "short_code",
        "type": "text",
        "id": "",
        "placeholder": "e.g. MT-A"
      },
      {
        "name": "google_maps_link",
        "type": "text",
        "id": "",
        "placeholder": "Google Maps Location URL"
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "facility_ids[]",
        "type": "checkbox",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "ground_image",
        "type": "file",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "price_per_hour",
        "type": "number",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "day_price",
        "type": "number",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "night_price",
        "type": "number",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "weekend_day_price",
        "type": "number",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "weekend_night_price",
        "type": "number",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "day_start_time",
        "type": "time",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "day_end_time",
        "type": "time",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "",
        "type": "checkbox",
        "id": "add_is24h",
        "placeholder": ""
      },
      {
        "name": "booking_start_time",
        "type": "time",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "booking_end_time",
        "type": "time",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## ground_facilities.php — Ground Facilities - Box Cricket Manager
**Headers:** Box Cricket Manager, Ground Facilities, Ground Facilities, Get the app
**Table Columns:** [['Icon', 'Name', 'Order', 'Status', 'Actions']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Add facility, Cancel, Save, Got it, Back, Submit
**Forms:** [
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "name",
        "type": "text",
        "id": "",
        "placeholder": "e.g. Floodlights"
      },
      {
        "name": "icon",
        "type": "text",
        "id": "",
        "placeholder": "bi-brightness-high"
      },
      {
        "name": "sort_order",
        "type": "number",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "name",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "icon",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "sort_order",
        "type": "number",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "name",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "icon",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "sort_order",
        "type": "number",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "name",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "icon",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "sort_order",
        "type": "number",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "name",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "icon",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "sort_order",
        "type": "number",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "name",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "icon",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "sort_order",
        "type": "number",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "name",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "icon",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "sort_order",
        "type": "number",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "name",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "icon",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "sort_order",
        "type": "number",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## partner_settings.php — Partner Management - Box Cricket Manager
**Headers:** Box Cricket Manager, Partner Management, Partner Management, Get the app
**Table Columns:** [['#', 'Name', 'Share %', 'Status', 'Actions']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Add Partner, Save, Disable, Got it, Back, Submit
**Forms:** [
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "partner_name",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "percentage",
        "type": "number",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "partner_name",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "percentage",
        "type": "number",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "partner_name",
        "type": "text",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "percentage",
        "type": "number",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "id",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## expense_add.php — Add Expense - Box Cricket Manager
**Headers:** Box Cricket Manager, Add Expense, Add Expense, Get the app
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Save Expense, Got it, Back, Submit
**Forms:** [
  {
    "action": "expense_add.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "",
        "type": "text",
        "id": "customTitle",
        "placeholder": "Enter custom title"
      },
      {
        "name": "amount",
        "type": "number",
        "id": "amount",
        "placeholder": "0.00"
      },
      {
        "name": "date",
        "type": "date",
        "id": "date",
        "placeholder": ""
      },
      {
        "name": "attachment",
        "type": "file",
        "id": "attachment",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "title",
        "options": [
          "Select category",
          "Rent",
          "Light",
          "Staff",
          "Other",
          "Custom..."
        ]
      },
      {
        "name": "created_by",
        "options": [
          "admin",
          "Partner",
          "Staff",
          "System Admin"
        ]
      }
    ]
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## booking_detail.php — Booking List - Box Cricket Manager
**Headers:** Box Cricket Manager, Booking List, Booking List, Upcoming Sessions, Get the app
**Table Columns:** [['#', 'Customer', 'Mobile', 'Date', 'Slot', 'Total', 'Status', 'Actions']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Filters, Filter, Cancel, Delete, Close, Got it, Back
**Forms:** [
  {
    "action": "",
    "method": "GET",
    "inputs": [
      {
        "name": "date_from",
        "type": "date",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "date_to",
        "type": "date",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "ground",
        "options": [
          "All",
          "MCGA",
          "MCGB",
          "MCGC"
        ]
      },
      {
        "name": "status",
        "options": [
          "All",
          "Confirmed",
          "Pending Payment",
          "Cancelled"
        ]
      },
      {
        "name": "preset",
        "options": [
          "All Time",
          "Today",
          "Yesterday",
          "This Week",
          "Last Week",
          "Last 7 Days",
          "Last 15 Days",
          "This Month",
          "Last Month",
          "Last 30 Days"
        ]
      }
    ]
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## payment_detail.php — Payments - Box Cricket Manager
**Headers:** Box Cricket Manager, Payments, Payments, Recent Payments, Get the app
**Table Columns:** [['#', 'Customer', 'Date', 'Slot', 'Ground', 'Total', 'Approval', 'Action']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Filters, Filter, Got it, Back, Submit
**Forms:** [
  {
    "action": "",
    "method": "GET",
    "inputs": [
      {
        "name": "date_from",
        "type": "date",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "date_to",
        "type": "date",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "ground",
        "options": [
          "All",
          "MCGA",
          "MCGB",
          "MCGC"
        ]
      },
      {
        "name": "mode",
        "options": [
          "All",
          "Cash",
          "Online",
          "Cash + Online",
          "Cash + Advance",
          "Online + Advance",
          "Cash + Online + Advance"
        ]
      },
      {
        "name": "approval",
        "options": [
          "All",
          "Pending",
          "Received",
          "Partial",
          "Approved",
          "Rejected"
        ]
      },
      {
        "name": "holding_user",
        "options": [
          "All",
          "admin",
          "Partner",
          "Staff"
        ]
      },
      {
        "name": "preset",
        "options": [
          "All Time",
          "Today",
          "Yesterday",
          "This Week",
          "Last Week",
          "Last 7 Days",
          "Last 15 Days",
          "This Month",
          "Last Month",
          "Last 30 Days"
        ]
      }
    ]
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## payment_edit.php — Payments - Box Cricket Manager
**Headers:** Box Cricket Manager, Payments, Payments, Recent Payments, Get the app
**Table Columns:** [['#', 'Customer', 'Date', 'Slot', 'Ground', 'Total', 'Approval', 'Action']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Filters, Filter, Got it, Back, Submit
**Forms:** [
  {
    "action": "",
    "method": "GET",
    "inputs": [
      {
        "name": "date_from",
        "type": "date",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "date_to",
        "type": "date",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "ground",
        "options": [
          "All",
          "MCGA",
          "MCGB",
          "MCGC"
        ]
      },
      {
        "name": "mode",
        "options": [
          "All",
          "Cash",
          "Online",
          "Cash + Online",
          "Cash + Advance",
          "Online + Advance",
          "Cash + Online + Advance"
        ]
      },
      {
        "name": "approval",
        "options": [
          "All",
          "Pending",
          "Received",
          "Partial",
          "Approved",
          "Rejected"
        ]
      },
      {
        "name": "holding_user",
        "options": [
          "All",
          "admin",
          "Partner",
          "Staff"
        ]
      },
      {
        "name": "preset",
        "options": [
          "All Time",
          "Today",
          "Yesterday",
          "This Week",
          "Last Week",
          "Last 7 Days",
          "Last 15 Days",
          "This Month",
          "Last Month",
          "Last 30 Days"
        ]
      }
    ]
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## cash_handover_detail.php — Cash Handover - Box Cricket Manager
**Headers:** Box Cricket Manager, Cash Handover, Cash Handover, Get the app
**Table Columns:** [['#', 'Amount', 'Date', 'To', 'Status', 'Notes', 'By', 'Actions']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Submit Handover, Cancel, Reject, Got it, Back, Submit
**Forms:** [
  {
    "action": "cash_handover.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "amount",
        "type": "number",
        "id": "amount",
        "placeholder": "0.00"
      },
      {
        "name": "date",
        "type": "date",
        "id": "date",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "handover_from",
        "options": [
          "Select who is handing over"
        ]
      },
      {
        "name": "handover_to",
        "options": [
          "Select who to hand over to"
        ]
      }
    ]
  },
  {
    "action": "",
    "method": "GET",
    "inputs": [
      {
        "name": "date_from",
        "type": "date",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "date_to",
        "type": "date",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "preset",
        "options": [
          "Last 7 Days",
          "Last 15 Days",
          "This Month",
          "Last 30 Days",
          "Custom"
        ]
      }
    ]
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## expense_edit.php — Expenses - Box Cricket Manager
**Headers:** Box Cricket Manager, Expenses, Expenses, Expense Records, Get the app
**Table Columns:** [['#', 'Title', 'Amount', 'Date', 'Attachment', 'By', 'Actions']]
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Filter, Got it, Back, Submit
**Forms:** [
  {
    "action": "",
    "method": "GET",
    "inputs": [
      {
        "name": "date_from",
        "type": "date",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "date_to",
        "type": "date",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "preset",
        "options": [
          "Last 7 Days",
          "Last 15 Days",
          "This Month",
          "Last 30 Days",
          "Custom Range"
        ]
      }
    ]
  },
  {
    "action": "",
    "method": "GET",
    "inputs": [
      {
        "name": "date_from",
        "type": "date",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "date_to",
        "type": "date",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "preset",
        "options": [
          "Last 7 Days",
          "Last 15 Days",
          "This Month",
          "Last 30 Days",
          "Custom Range"
        ]
      }
    ]
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## bulk_slot_rule_add.php — Add Bulk Slot Rule - Box Cricket Manager
**Headers:** Box Cricket Manager, Add Bulk Slot Rule, Add Bulk Rule, Add Bulk Slot Rule, Get the app
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Check Conflicts & Preview, Apply Rule, Got it, Back, Submit
**Forms:** [
  {
    "action": "",
    "method": "GET",
    "inputs": [
      {
        "name": "start_date",
        "type": "date",
        "id": "start_date",
        "placeholder": ""
      },
      {
        "name": "end_date",
        "type": "date",
        "id": "end_date",
        "placeholder": ""
      },
      {
        "name": "start_time",
        "type": "time",
        "id": "start_time",
        "placeholder": ""
      },
      {
        "name": "end_time",
        "type": "time",
        "id": "end_time",
        "placeholder": ""
      },
      {
        "name": "customer_name",
        "type": "text",
        "id": "customer_name",
        "placeholder": "E.g., Coaching Academy"
      },
      {
        "name": "reason",
        "type": "text",
        "id": "reason",
        "placeholder": "E.g., Pitch Maintenance"
      },
      {
        "name": "show_in_list",
        "type": "radio",
        "id": "sil_yes",
        "placeholder": ""
      },
      {
        "name": "show_in_list",
        "type": "radio",
        "id": "sil_no",
        "placeholder": ""
      }
    ],
    "selects": [
      {
        "name": "ground",
        "options": [
          "-- Select Ground --",
          "MCGA",
          "MCGB",
          "MCGC"
        ]
      },
      {
        "name": "days_of_week[]",
        "options": [
          "Monday",
          "Tuesday",
          "Wednesday",
          "Thursday",
          "Friday",
          "Saturday",
          "Sunday"
        ]
      },
      {
        "name": "slot_type",
        "options": [
          "Block Slot (Maintenance/Unavailable)",
          "Create Booking (Recurring Customer)"
        ]
      }
    ]
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## daily_book_pdf.php — 

---

## activity_logs.php — Activity Logs - Box Cricket Manager
**Headers:** Box Cricket Manager, Activity Logs, Activity Logs, Get the app
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Got it, Back, Submit
**Forms:** [
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---

## system_cache.php — Optimization & Cache - Box Cricket Manager
**Headers:** Box Cricket Manager, Optimization & Cache, Optimization &amp; Cache, Get the app
**Buttons:** Retry, Enable PWA Debug, 12, Mark all read, admin, Ignite Deep Clean & Optimization, Got it, Back, Submit
**Forms:** [
  {
    "action": "",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      }
    ],
    "selects": []
  },
  {
    "action": "booking_actions.php",
    "method": "POST",
    "inputs": [
      {
        "name": "csrf_token",
        "type": "hidden",
        "id": "",
        "placeholder": ""
      },
      {
        "name": "_action",
        "type": "hidden",
        "id": "bookingReasonAction",
        "placeholder": ""
      },
      {
        "name": "booking_id",
        "type": "hidden",
        "id": "bookingReasonId",
        "placeholder": ""
      },
      {
        "name": "return_to",
        "type": "hidden",
        "id": "bookingReasonReturn",
        "placeholder": ""
      }
    ],
    "selects": []
  }
]

---
