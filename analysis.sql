--Count the number of codes in each group
SELECT hcpcs_group, COUNT(*) AS code_count
FROM hcpcs
GROUP BY hcpcs_group
ORDER BY code_count DESC;

--Top 5 categories with the highest number of codes
SELECT hcpcs_group, COUNT(*) AS code_count
FROM hcpcs
GROUP BY hcpcs_group
ORDER BY code_count DESC
LIMIT 5;

--Find all codes that have changed descriptions over time
SELECT hcpcs_code, COUNT(DISTINCT long_description) AS desc_versions
FROM hcpcs
GROUP BY hcpcs_code
HAVING COUNT(DISTINCT long_description) > 1;

--Show codes that were active in 2022 but expired before 2024
SELECT hcpcs_code, long_description, effective_date, end_date
FROM hcpcs_codes
WHERE effective_date <= '2022-12-31' AND end_date < '2024-01-01';
