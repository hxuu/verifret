-- Local development only. Creates the first administrator.
-- Sign in at http://localhost:3000/login and change this password immediately.
select verification.create_admin('admin@verifret.local', 'Verifret-Admin-2026', 'Verifret administrator');
