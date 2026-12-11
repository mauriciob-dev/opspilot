INFRA_DIR="$HOME/Documents/Projects/Nestjs/opspilot/infra"

export AWS_REGION=us-west-2
export URL=$(aws cloudformation describe-stacks --stack-name OpsPilotTarget \
  --query "Stacks[0].Outputs[?OutputKey=='Url'].OutputValue" --output text)
export QUEUE_URL=$(aws cloudformation describe-stacks --stack-name OpsPilotTarget \
  --query "Stacks[0].Outputs[?OutputKey=='IncidentQueueUrl'].OutputValue" --output text)
export TOKEN=$(cat "$INFRA_DIR/.chaos-token")

echo "URL=$URL"
echo "TOKEN length=${#TOKEN}"