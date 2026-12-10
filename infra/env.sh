export AWS_REGION=us-west-2
export URL=$(aws cloudformation describe-stacks --stack-name OpsPilotTarget \
  --query "Stacks[0].Outputs[?OutputKey=='Url'].OutputValue" --output text)
export TOKEN=$(cat "$(dirname "${BASH_SOURCE[0]}")/.chaos-token")
echo "URL=$URL"