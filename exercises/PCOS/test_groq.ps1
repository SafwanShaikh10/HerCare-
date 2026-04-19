$body = @{ message = 'What is PCOS?' } | ConvertTo-Json
$response = Invoke-RestMethod -Uri 'http://localhost:3000/ai/chat' -Method POST -ContentType 'application/json' -Body $body
Write-Host "=== CHATBOT TEST ==="
Write-Host $response.reply
Write-Host ""

$body2 = @{ ingredients = 'chicken, broccoli, eggs, garlic, olive oil' } | ConvertTo-Json
$response2 = Invoke-RestMethod -Uri 'http://localhost:3000/ai/meal-plan' -Method POST -ContentType 'application/json' -Body $body2
Write-Host "=== MEAL PLANNER TEST ==="
if ($response2.recipes) {
    $response2.recipes | ForEach-Object { Write-Host "Recipe: $($_.name)" }
} else {
    Write-Host "Raw: $($response2.raw)"
}
