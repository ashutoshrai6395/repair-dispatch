SELECT technician, slot, name, status
FROM schedule JOIN customers ON customers.id = schedule.customer
JOIN visits USING(day,customer)
WHERE day = (now() AT TIME ZONE 'Asia/Kolkata')::date + 1
ORDER BY technician,slot;
