-- Run once on existing databases. Preserve individually provisioned scrypt passwords.
UPDATE users
SET password_hash = '!disabled'
WHERE id IN (
    '550e8400-e29b-41d4-a716-446655440999',
    '550e8400-e29b-41d4-a716-446655440998',
    '550e8400-e29b-41d4-a716-446655440997',
    '550e8400-e29b-41d4-a716-446655440996',
    '550e8400-e29b-41d4-a716-446655440995'
)
AND password_hash LIKE '$2%';
