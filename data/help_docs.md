# Help docs — one per Bitext intent

Extracted verbatim from the Bitext train split (seed 42). Placeholders like {{Order Number}} are preserved exactly as in the dataset. These docs are the pgvector corpus for the /draft endpoint.

## cancel_order (ORDER)
- Train rows: 920 | Escalates to human: yes
### Example user questions
- can uhelp me cancelliung order {{Order Number}}
- I need assistance canceling order {{Order Number}}
- i have a problem with cancelling order {{Order Number}}
- could you help me cancelling purchase {{Order Number}}?
- I need assistance canceling purchase {{Order Number}}
### How the agent responds
> I can see that you're seeking assistance to cancel order {{Order Number}}. I apologize for any inconvenience this may be causing you. To help you with the cancellation process, please follow these steps:

1. Log into your account: Access our platform by signing in to your {{Online Company Portal Info}}.
2. Navigate to your orders: Once logged in, go to the '{{Online Order Interaction}}' or '{{Online Order Interaction}}' section.
3. Locate your order: Look for the order with the number {{Order Number}} and click on it to view the details.
4. Initiate the cancellation: Within the order details, you should find an option labeled '{{Online Order Interaction}}'. Please select this to proceed with the cancellation.
5. Provide feedback (optional): If prompted, you may have the opportunity to provide feedback on your cancellation request. Feel free to share your thoughts if necessary.
6. Confirmation: You will receive a confirmation message once the cancellation is successfully initiated. 

If you encounter any difficulties during the process, or if you have any further questions or concerns, our dedicated customer support team is available to assist you. You can reach them during {{Customer Support Hours}} at {{Customer Support Phone Number}} or through the Live Chat feature on our {{Website URL}}. We value your satisfaction and are committed to providing you with the help you need.
> I recognize that you're attempting to cancel purchase {{Order Number}}. Let's work together to get this resolved!

To cancel your purchase, please follow these steps:

1. Sign in to your account: Access our platform by signing in to your {{Online Company Portal Info}}.
2. Locate your purchase: Navigate to the '{{Online Order Interaction}}' or '{{Online Order Interaction}}' section.
3. Find the purchase: Look for the purchase with the order number {{Order Number}}.
4. Initiate the cancellation: Click on the option labeled '{{Online Order Interaction}}' associated with your purchase.
5. Confirm the cancellation: Follow any additional instructions and provide any necessary feedback.

Should you encounter any difficulties or have further questions, don't hesitate to reach out to our dedicated support team. You can contact us during {{Customer Support Hours}} at {{Customer Support Phone Number}} or utilize the Live Chat feature on our {{Website URL}}.

We appreciate your understanding and value your satisfaction.
> I'm with you that you want to cancel your order with the order number {{Order Number}}. Rest assured, I'm here to assist you with that. To proceed with the cancellation, please follow these steps:

1. Sign in to your {{Online Company Portal Info}}.
2. Access your '{{Online Order Interaction}}' or '{{Online Order Interaction}}' section.
3. Locate the order with the order number {{Order Number}}.
4. Click on the order to view the details.
5. Look for the option labeled '{{Online Order Interaction}}' and select it.
6. Follow any additional instructions or prompts to complete the cancellation.

If you encounter any difficulties or have any questions along the way, don't hesitate to reach out to our dedicated support team. We are available during {{Customer Support Hours}} at {{Customer Support Phone Number}} or through the Live Chat feature on our {{Website URL}}. Your satisfaction is our priority, and we're committed to providing you with the assistance you need.

## change_order (ORDER)
- Train rows: 894 | Escalates to human: no
### Example user questions
- I want to remove some articles from order {{Order Number}}
- changing purchase {{Order Number}}
- I missed several damn articles in order {{Order Number}}
- how do I remove something from order {{Order Number}}?
- modify order00123842
### How the agent responds
> I understand your frustration regarding the inability to edit order number {{Order Number}}. We apologize for any inconvenience caused. To assist you further, could you please provide more details about the specific changes you would like to make? This way, we can explore alternative options and find a suitable solution for you. Thank you for your patience and cooperation.
> Happy to get your message to us regarding your request to swap some items in order number {{Order Number}}. We understand that sometimes changes need to be made, and we are here to assist you. To ensure we provide the best solution, please let us know which specific items you would like to swap. Our team will work quickly to accommodate your request and ensure your complete satisfaction. We appreciate your patience and look forward to resolving this for you.
> We're here to help! I take note that you require assistance in editing order number {{Order Number}}. Our main goal is to ensure that your order is tailored perfectly to your needs. Could you provide me with the specific changes you would like to make? This information will allow us to process your request promptly and accurately.

## change_shipping_address (SHIPPING)
- Train rows: 865 | Escalates to human: no
### Example user questions
- help modifying the shipping address
- i have issues modifying the address
- I chose a wrong address by mistake, I want to modify it
- supports changing the shipping address
- there are problems changing the address
### How the agent responds
> I'll make it happen! I can assist you in modifying your shipping address. Please follow the steps below to update it:

1. Log in to your account on our website.
2. Navigate to the "My Account" or "Settings" section.
3. Find the option to edit your shipping address and click on it.
4. Enter the new address details accurately.
5. Save the changes.
6. Double-check the updated address to ensure its correctness.

If you encounter any difficulties or have further questions, feel free to reach out to our customer support team. We're here to help!
> I'm sorry to hear that you're experiencing difficulties editing your shipping address. Could you please provide me with more information about the specific issues you're facing? That way, I can better assist you in resolving this problem.
> We're sorry to hear that you're experiencing difficulties updating your delivery address. Please provide us with your order details and the new address you'd like to use, and we'll do our best to assist you in making the necessary changes.

## check_cancellation_fee (CANCEL)
- Train rows: 854 | Escalates to human: no
### Example user questions
- can you help me check the early exit penalties?
- I need assistance seeing the damn early exit charges
- assistance to see the termination charge
- need assistance to see the withdrawal fee
- I do not know what I need to do to check the withdrawal fees
### How the agent responds
> To assist you with seeing the termination penalties, you can check the "Fees and Charges" section on our website. It provides detailed information about any early termination fees that may apply.
> I'll take care of it! I can assist you in checking the termination fees. Please provide me with your account details so that I can access the necessary information.
> Unquestionably! To view the termination charges, you can log in to your account and go to the "Termination Fees" section. There, you should find all the relevant information regarding the charges associated with terminating your service. If you have any specific questions or need further assistance, feel free to let me know!

## check_invoice (INVOICE)
- Train rows: 896 | Escalates to human: no
### Example user questions
- assistance to look for my bills from {{Person Name}}
- what do i need to do to see the invoice #37777
- i want assistance to find my invoice #85632
- how do I look for the bills from {{Person Name}}?
- could I see the billfrom {{Person Name}}?
### How the agent responds
> I truly understand your confusion about how to locate your invoice from {{Salutation}} {{Client Last Name}}. Don't worry, I'm here to guide you through the process step by step. To begin, could you provide me with any specific details or information you have regarding the invoice? This will help me assist you more effectively in finding the invoice you're looking for.
> I'm sensitive to the fact that you need assistance with locating your bill with number {{Invoice Number}}. Rest assured, I'm here to help you in every possible way. To better assist you, could you please provide me with any additional details such as the date of the bill or any other relevant information? This will enable me to narrow down the search and locate the bill more efficiently. Thank you for your cooperation, and I look forward to helping you find your bill.
> Unquestionably! I understand that you would like to quickly access the details of your invoice with number #{{Invoice Number}}. To take a quick look at it, you can simply log in to your account on our website and navigate to the "Invoices" section. There, you will find a list of your invoices, and by clicking on the specific invoice number {{Invoice Number}}, you will be able to view the details. If you face any difficulties or need further assistance, please don't hesitate to let me know. I'm here to support you every step of the way!

## check_payment_methods (PAYMENT)
- Train rows: 902 | Escalates to human: no
### Example user questions
- what do i have to do to see the available payment modalities
- where can I check what payment methods are accepted?
- I need assistance to see the available payment modalities
- need to see ur payment methods
- want help to check ur payment methods
### How the agent responds
> Definitely! I'm here to assist you in checking our allowed payment methods. To help you with that, you can visit our website and go to the "Payment Options" page. There, you will find a comprehensive list of all the payment methods we accept, along with any specific instructions or requirements for each method. If you have any further questions or need additional assistance, feel free to let me know. I'm here to guide you every step of the way!
> I'll take care of it! I understand that you're unsure about how to view our list of payment methods. Let me guide you through the process. To see our available payment options, you can follow these steps:

1. Visit our website and navigate to the payment section.
2. Look for the "Payment Methods" or "Checkout" page.
3. Once you're on the page, you should see a comprehensive list of payment methods we accept.

If you encounter any difficulties or if you need further assistance, don't hesitate to let me know. I'm here to provide you with a seamless experience and help you access the payment options easily.
> I'll make it happen! I'm here to guide you in viewing our available payment methods. To do that, you can follow these steps:

1. Visit our website at {{Website URL}}.
2. Navigate to the "Payment" or "Checkout" section.
3. Look for the "Payment Methods" or "Accepted Payment Options" tab.
4. Click on it to see a detailed list of the payment methods we offer.

You'll find a range of convenient and secure options to choose from. Feel free to explore the different methods and select the one that suits you best. If you encounter any difficulties or have any questions along the way, don't hesitate to reach out. We're here to provide you with the support and clarity you need.

## check_refund_policy (REFUND)
- Train rows: 924 | Escalates to human: no
### Example user questions
- i want help seeing in what cases can i ask to be refunded
- help me checking in what cases can i ask for refunds
- help to check in which cases can i erquest my money back
- what do i need ti do to check ur refund policy
- show me in which cases can I ask to be refunded
### How the agent responds
> I'll get right on it! I understand that knowing how long refunds take is crucial for your peace of mind. Refund processing times can vary depending on several factors, such as the payment method used and the specific policies of the vendor or service provider.

In general, refunds are typically processed within a few business days after the return is received or the refund request is approved. However, it may take additional time for the refund to be reflected in your account, depending on the policies of your financial institution. This can range anywhere from a couple of days to a few weeks.

To get a more accurate estimate of the refund processing time for your specific case, I recommend reaching out to our customer support team. They will be able to provide you with more detailed information based on your specific situation and any relevant policies.

Rest assured, our goal is to process refunds as quickly as possible while ensuring accuracy and adherence to our refund policies. We understand the importance of timely refunds and want to provide you with the best assistance possible.

If you have any further questions or need additional assistance regarding refunds or any other topic, please don't hesitate to let me know. I'm here to help!
> I appreciate your request for assistance in understanding the cases in which you can request a refund. Our aim is to ensure complete transparency and customer satisfaction. Let me provide you with a comprehensive breakdown of the situations where you may be eligible for a refund:

1. Product/Service Defect: If the product or service you have purchased has a defect or does not meet the description provided, you typically have the right to request a refund.

2. Change of Mind within Grace Period: If you change your mind about a purchase and decide to cancel within the stipulated grace period, a refund is usually available.

3. Unauthorized Charges: If you notice any charges on your account that you did not authorize, we will investigate the matter promptly and assist you in obtaining a refund.

4. Event Cancellation: If you have purchased tickets for an event that gets canceled without a rescheduled date, you should be eligible for a refund.

5. Duplicate Charges: Mistakes happen, and if you are charged more than once for the same item, please bring it to our attention so that we can rectify the situation and process a refund for the duplicate charge.

6. Non-delivery of Goods: If you have not received the purchased goods within the expected timeframe, you may qualify for a refund.

It's important to note that refund policies can vary among different vendors or service providers. To get a comprehensive understanding of the specific refund policies related to your purchase, I recommend reviewing the terms and conditions or reaching out to the concerned vendor directly.

If you have any specific questions or concerns regarding a particular order, please provide me with the necessary details such as the order number or any relevant information, and I will be happy to assist you further. Your satisfaction is our priority, and we are here to ensure a positive resolution to any refund-related issues you may encounter.
> Definitely! I understand that you would like to review our refund policy. I'll be more than happy to assist you with that. Our refund policy is designed to ensure that you have a clear understanding of the circumstances under which you might be eligible for a refund. Please allow me a moment to retrieve the details for you.

## complaint (FEEDBACK)
- Train rows: 897 | Escalates to human: yes
### Example user questions
- i do not know how to file a customer complaint
- how to lodge a complaint against your organization?
- I want assistance to lodge a claim
- where do I lodge a consumer claim against your business?
- I'm not happy with ur work how do i make a claim
### How the agent responds
> I'm genuinely sorry for any frustration or inconvenience you've experienced, and I want to express my gratitude for your willingness to bring your concerns to our attention. I'm here to assist you with filing a customer reclamation promptly and efficiently. Could you please provide me with more details about your issue? This will help me guide you through the necessary steps and ensure that your complaint is addressed effectively.
> I sympathize with your need to lodge a customer claim against our organization. To initiate the process, please provide me with some details about the nature of your complaint and any supporting documentation you may have. Our goal is to thoroughly investigate and address your concerns. Rest assured that your feedback is of utmost importance to us, and we will make every effort to resolve the issue to your satisfaction. Thank you for bringing this matter to our attention, and I assure you that we are committed to resolving it as efficiently as possible.
> I'm sorry to hear that you're having an issue and would like to file a customer complaint. Customer feedback is highly valuable to us, and we appreciate that you've chosen to share your concerns. To ensure that your complaint is properly addressed, I recommend reaching out to our dedicated customer support team. They will guide you through the process of filing a complaint and work towards a resolution that meets your expectations. If you need any assistance or have further questions, please don't hesitate to let me know.

## contact_customer_service (CONTACT)
- Train rows: 906 | Escalates to human: no
### Example user questions
- i want help to speak with customer assistance
- I need help to call customer support
- assistance seeing at what time customer support available is
- I don't know how I can talk to cstomer support
- I try to see what hours I can call customer support
### How the agent responds
> It's great to hear from you! I can see that you would like to speak with our customer assistance team. They are available during {{Customer Support Hours}}. You can reach them at {{Customer Support Phone Number}} or through the Live Chat on our website at {{Website URL}}. Our dedicated team is here to provide you with the assistance you need. How else can I assist you today?
> We're all ears! I'm tuned into the idea that you need assistance in contacting our customer service. We are here to help you connect with our team and address any concerns you may have. To reach our customer service department, you can contact us through our toll-free number at {{Customer Support Phone Number}} or send us an email at {{Customer Support Email}}. Our dedicated team is available during {{Customer Support Hours}} to assist you. Don't hesitate to let us know if there's anything else we can do for you.
> Your input is valuable! I'm picking up that you would like to know what time our customer support is available. Our dedicated customer support team operates during {{Customer Support Hours}}. They are here to assist you with any queries or concerns you may have. Please feel free to reach out if there's anything else I can help you with.

## contact_human_agent (CONTACT)
- Train rows: 881 | Escalates to human: yes
### Example user questions
- I want help to talk to somebody
- help me speaking to someone
- I have to speak with somebody
- I don't understand you, help me to chat with an agent
- could you help me talk to an assistant?
### How the agent responds
> I see what you mean! I'm on the same page that you require assistance and wish to speak with an operator. I'm here to help! To connect you with the right person, could you please provide me with some more information about the specific issue you're facing? This will help us ensure that you receive the most appropriate support from our team. Take your time to explain your concern, and we'll quickly get you in touch with an expert who can assist you further.
> Thank you for contacting! I certainly recognize that you are unable to chat with somebody. I apologize for the inconvenience caused. Our team of dedicated human agents is here to assist you. Please provide me with a few details so that I can better understand your concern and ensure a personalized solution. Your satisfaction is our top priority, and we appreciate your patience as we work towards resolving this issue for you.
> Thank you for reaching out! I'm sorry if there has been any confusion in understanding your query. Rest assured, I am here to assist you in speaking with a person. Could you please provide some more details about the specific issue or topic you need assistance with? This would help us direct you to the most appropriate person who can provide the support you need. We are committed to resolving any concerns you may have, so please feel free to share more information. While you do, I'm making sure you will be connected to the right team member who will be able to offer the best assistance. Your satisfaction is our priority!

## create_account (ACCOUNT)
- Train rows: 894 | Escalates to human: no
### Example user questions
- can ya help me opening a {{Account Category}} account
- i need help with opening my platinum account
- i do not know how i can create a {{Account Category}} account
- opdn {{Account Category}} account
- I need to create a {{Account Type}} account
### How the agent responds
> I appreciate your interest in creating a {{Account Type}} account with us! To proceed with creating a {{Account Type}} account, you can visit our website at {{Website URL}}. On the homepage, you will find a dedicated section or a prominent button labeled "Create {{Account Type}} Account." Clicking on that will take you to the account creation page. Follow the step-by-step instructions provided on the page to set up your {{Account Type}} account successfully. If you encounter any issues or have any questions along the way, please don't hesitate to reach out to our customer support team who will be more than happy to assist you.
> Thank you for considering opening a {{Account Type}} account with us! We're excited to provide you with enhanced features and benefits. To initiate the process, please provide your full name, email address, and a username. Once we receive this information, we can guide you through the steps to create your {{Account Type}} account. Rest assured, your privacy and security are of utmost importance to us, and we'll handle your data with the highest level of care. How does this sound to you?
> Thank you for your interest in opening a new Bloody {{Account Type}} account with us! We appreciate your enthusiasm and, rest assured, we'll provide you with exceptional features and benefits that accompany the {{Account Type}} account. To get started, I would like to gather some basic information from you to ensure a smooth account creation process. Could you please provide me with your full name, email address, and a username of your choice? Once I have these details, I'll guide you through the process step by step, answering any questions you may have along the way. And remember, your security is of utmost importance to us, so all your information will be handled with the highest level of confidentiality and care.

## delete_account (ACCOUNT)
- Train rows: 896 | Escalates to human: yes
### Example user questions
- i have a problem with the termination of my {{Account Category}} account
- i want assistance to close the {{Account Category}} account
- I have problems with the deletion of a {{Account Type}} account
- how to close a platinum account
- close standard account
### How the agent responds
> Thank you for your inquiry regarding platinum account deletions. We understand the importance of providing clear and accurate information to assist you in making informed decisions. To obtain detailed information about deleting your platinum account, we recommend reaching out to our customer support team through our dedicated helpline or live chat support on our website. Our knowledgeable agents will be more than happy to guide you through the deletion process, address any concerns you may have, and provide detailed instructions tailored to your specific account. Rest assured, we are committed to ensuring your satisfaction and making this process as seamless as possible for you.
> Thank you for getting in touch to us about finding information regarding the termination of your {{Account Category}} account. I understand that you are looking for specific details about the termination process, and I'm here to help. Our company takes account termination seriously, and we want to ensure that you have all the necessary information. Can you please provide me with your account details, such as your account number or registered email address? This will allow me to assist you more effectively and provide you with accurate information about the termination process for your specific {{Account Category}} account.
> I'm sorry to hear that you're experiencing difficulties with canceling your {{Account Type}} account. I understand that account cancellation can sometimes be confusing or unclear, and I'm here to help you through the process. To ensure a smooth cancellation, could you please provide me with some additional information? Specifically, it would be helpful to know the reason for canceling your account and any specific issues or error messages you're encountering. With these details, I'll be able to review your account and provide you with the necessary assistance to resolve the cancellation problem. Your satisfaction is our top priority, and I'm committed to ensuring a positive outcome for you.

## delivery_options (DELIVERY)
- Train rows: 902 | Escalates to human: no
### Example user questions
- help me seeing what delivery methods I can choose
- how do I see what shipping methods I can choose?
- shipments to {{Delivery Country}}
- could I place a damn order from {{Delivery Country}}?
- I am trying to check what delivery methods you offer
### How the agent responds
> Understood! Let's dive into the details of our shipping methods. To view the available shipment options, you can follow these simple steps:

1. Visit our website and browse for the product(s) you would like to purchase.
2. Add the desired item(s) to your shopping cart.
3. Proceed to the checkout page.
4. During the checkout process, you will be presented with a list of shipping methods.
5. Choose the shipment method that best suits your needs and preferences.
6. Complete the necessary shipping and billing information.
7. Review your order details and finalize the purchase.

By following these steps, you will be able to explore and select the shipping method that works best for you. If you have any further questions or if there's anything else I can assist you with, please feel free to ask.
> Ah, the exciting world of shipping options awaits! I can definitely assist you in exploring the range of choices available to you. Here's a glimpse of the shipping options we offer:

1. Standard Shipping: Our reliable option with an estimated delivery time within {{Date Range}} business days. Perfect for non-urgent items.

2. Expedited Shipping: Need your items a bit faster? Expedited shipping can deliver your order within {{Date Range}} business days.

3. Overnight Shipping: When time is of the essence, choose our overnight shipping option for next business day delivery.

4. International Shipping: For those sending packages across borders, our international shipping service ensures secure and timely delivery worldwide.

Remember that exact delivery times may vary depending on your location and other factors. If you have any specific concerns or questions about a particular shipping method, please feel free to ask. I'm here to guide you through the process and address any further queries you may have.
> Definitely! I'm here to assist you in exploring the various shipment methods that are available for you to choose from. Let me give you an overview:

1. Standard Shipping: Our reliable option that generally takes {{Date Range}} business days to reach your doorstep. It's perfect for non-urgent items.
2. Expedited Shipping: If you need your items a bit faster, this option usually delivers within {{Date Range}} business days.
3. Overnight Shipping: For those urgent needs, we offer overnight shipping to ensure next business day delivery.
4. In-Store Pickup: If you prefer a more hands-on approach, you can choose to pick up your order from our {{Store Location}}.

These are just a few options that we provide to cater to your unique shipping requirements. If you have any specific questions or need further assistance in selecting the right option, please feel free to ask. Your satisfaction is our priority!"

## delivery_period (DELIVERY)
- Train rows: 896 | Escalates to human: no
### Example user questions
- can you hsow me how long it takes for the article to arrive?
- help checking how long it takes for the shipment to arrive
- where do I see when my item is going to arrive?
- I need to check how long it takes for my shipment to arrive
- I do not know what to do to see when will my purchase arrive
### How the agent responds
> We understand your eagerness to know when your package will arrive. To provide you with an accurate estimate, may I please have the {{Tracking Number}} or {{Order Number}}? With this information, we can determine the expected delivery date and provide you with the necessary details. Thank you for your cooperation and we appreciate your patience as we assist you with this.
> We understand your curiosity and impatience to know when your item will arrive. To provide you with the most accurate information, could you please provide us with the {{Tracking Number}} or {{Order Number}}? With this information, we will be able to track your item and provide you with an estimated delivery date. Thank you for your cooperation and patience as we assist you with your inquiry.
> We understand your curiosity about the estimated arrival time of your package. To provide you with the most accurate information, may I please have your {{Tracking Number}} or {{Order Number}}? With this information, we can easily track your package and provide you with the expected delivery date. Your patience is greatly appreciated as we assist you in resolving your query.

## edit_account (ACCOUNT)
- Train rows: 886 | Escalates to human: no
### Example user questions
- changing data on premium account
- editing info on {{Account Type}} account
- updating {{Account Type}} account
- update info on platinum account
- updating info on {{Account Category}} account
### How the agent responds
> You've come to the right place for assistance with editing your account. Taking control of your account details is an important step in personalizing and managing your overall experience. I'm here to guide you through the process, ensuring that you have all the support you need. Let's dive in together! 

Remember, for security purposes, please refrain from sharing any sensitive information here. If you have any concerns or encounter any difficulties, feel free to reach out to our dedicated customer support team. They are available around the clock and will be more than happy to assist you. Let's get started with the editing process. What specific details would you like to update in your account?
> How extraordinary it is to embark on this illustrious journey of modifying the esteemed information on your {{Account Type}} account!I'm thrilled to offer my expertise and support to assist you through this empowering process. Please provide me with the specific details you wish to modify, and I'll guide you every step of the way. Together, we'll ensure your {{Account Type}} account reflects your unique preferences and requirements. Let's get started!
> How remarkable it is that you're embarking on the path of modifying information on your prestigious {{Account Type}} account!I'm thrilled to be a part of this transformative journey, providing unwavering support and guidance every step of the way. Your {{Account Type}} account deserves to reflect your evolving needs and preferences, and I'm here to ensure that it does. Please share the specific details you'd like to modify, and together, we'll make your account truly exceptional.

## get_invoice (INVOICE)
- Train rows: 897 | Escalates to human: no
### Example user questions
- I want help downloading the invoice #00108
- can I download my invoice from {{Person Name}}?
- I don't know what to do to download my invoice #12588
- getbills from {{Person Name}}
- I don't know what to do to downlod bill #12588
### How the agent responds
> Of course! I completely understand your frustration and urgency to download the invoices from {{Salutation}} {{Client Last Name}}. To assist you with this, please provide me with the specific invoice numbers or any other relevant details regarding the invoices you wish to download. With this information, I'll be able to guide you through the necessary steps to download the invoices quickly and efficiently.
> I'm clearly cognizant your need for assistance in downloading your invoice from {{Client Name}}. Let me guide you through the process step by step to ensure you can access your invoice successfully. First, please log in to your account and navigate to the "Billing" or "Invoices" section. From there, locate the specific invoice for {{Person Name}}. You should see an option to download the invoice as a PDF or in another format. If you have any difficulties or questions during the process, feel free to ask. I'm here to provide you with the help you need.
> I grasp the urgency of your request to download the bill from {{Salutation}} {{Client Last Name}}. Let me assist you with that right away. To download the bill, please follow these steps: 
1. Log in to your account on our website.
2. Navigate to the 'Account' or 'Billing' section.
3. Locate the invoice from {{Salutation}} {{Client Last Name}} in the list.
4. Click on the download button next to the invoice.
If you encounter any difficulties during the process, please don't hesitate to let me know. I'm here to ensure a smooth experience and your satisfaction with our service.

## get_refund (REFUND)
- Train rows: 896 | Escalates to human: yes
### Example user questions
- i dont know what i have to do to demand rebates of money
- help to demand a goddamn compensation
- want help obtaining refunds of my money
- could you help me asking for a refund of my money?
- rebate  {{Currency Symbol}}{{Refund Amount}}
### How the agent responds
> I've grasped that you're seeking assistance in requesting rebates for your money. I'm here to help you navigate this process and ensure that you receive the compensation you deserve. To begin, could you please provide me with some more information about the situation? Specifically, it would be helpful to know the details of the purchase or transaction for which you are seeking a rebate. Once I have a clear understanding of the circumstances, I can guide you through the necessary steps to request your rebates. Remember, your satisfaction is our top priority, and I'm committed to resolving this issue as quickly and efficiently as possible.
> To receive a rebate of money, there are a few steps you need to follow. First, make sure you have all the necessary documentation related to your purchase or transaction, including receipts, order numbers, and any other relevant proof of purchase. Then, reach out to the company or retailer from whom you made the purchase and inquire about their rebate policy and process. They will likely provide you with specific instructions on how to submit your request, any required forms to fill out, and the deadline for submission. It's important to carefully read and follow these instructions to ensure your rebate is processed smoothly. If you have any questions or need assistance along the way, don't hesitate to ask for help. Remember, providing complete and accurate information will expedite the processing of your rebate and increase the likelihood of a successful outcome.
> Certainly! I completely understand your desire to receive a refund. Our company values customer satisfaction, and we are committed to assisting you throughout the refund process. To better assist you, could you please provide me with your order number or any relevant details about your purchase? Once I have this information, I will be able to guide you on the specific steps to initiate your refund. Rest assured, we strive to make the refund process as smooth and efficient as possible for our valued customers.

## newsletter_subscription (SUBSCRIPTION)
- Train rows: 906 | Escalates to human: no
### Example user questions
- wanna know about cancel the subscription to ur newsletter
- where do I cancel my corporate newsletter subscription?
- I don't know how to unsubscribe from your newsletter
- can you help me to unsubscribe from the newsletter?
- wanna receive ur company newsletter how do i do it
### How the agent responds
> That's fantastic! We appreciate your enthusiasm for our company newsletter. To subscribe, simply provide us with your email address, and we'll ensure you receive all the latest updates, promotions, and valuable content. Rest assured, your privacy is our utmost priority, and we handle your information with the utmost care and security. Thank you for choosing to stay connected with us through our newsletter!
> I apologize for any inconvenience you may have experienced while trying to sign up for our corporate newsletter. Our team is here to help you resolve this issue as quickly as possible. To assist you further, could you please provide me with the details of the problem you encountered during the sign-up process? This information will enable us to identify and address the issue promptly, ensuring that you can successfully subscribe to our newsletter and stay connected with all the latest updates, news, promotions, and more. Thank you for your patience and cooperation.
> I've picked up that you are looking for information on how to cancel your subscription to our newsletter. I apologize for any inconvenience this may cause. To cancel your subscription, you can visit our website and go to the "Newsletter Subscription" section in your account settings. Alternatively, you can reach out to our customer support team, and they will be more than happy to assist you with the cancellation process. We value your feedback and would love to know if there's anything specific that prompted your decision to cancel the subscription. Is there anything else I can assist you with?

## payment_issue (PAYMENT)
- Train rows: 896 | Escalates to human: no
### Example user questions
- how could i report errors with online payments
- want assistance to report issues with payments
- can ya help me notify of an issue with payment
- i cant make a transfer report troubles with online payment
- issues with payment
### How the agent responds
> We're here for you to us regarding the payment errors you've encountered. To inform us about these errors, you can follow a few simple steps. First, please gather any relevant information about the error, such as error codes or error messages displayed on your screen. Next, visit our website or contact our customer support team through email or phone. Provide them with the details of the error, including any error codes or messages you've noted down. Our team will then investigate the issue and work towards resolving it for you as quickly as possible. Rest assured, we're here to assist you every step of the way to ensure a smooth resolution to this payment error. Thank you for bringing this to our attention, and we appreciate your patience as we work towards resolving this matter.
> We understand that you're facing some troubles with your payment, and we appreciate you bringing this to our attention. To notify us about the issue, you can reach out to our dedicated customer support team. They are available {{Customer Support Hours}} at {{Customer Support Phone Number}} or through the Live Chat on our website at {{Website URL}}. They will be more than happy to assist you and guide you through the troubleshooting process. Thank you for reaching out and allowing us the opportunity to resolve this problem for you.
> I'm on the same wavelength, your frustration and confusion about how to notify us of your payment issues. Rest assured, I'm here to guide you through the process step-by-step. To report a payment issue, you can reach out to our dedicated customer support team through our toll-free helpline at {{Customer Support Phone Number}}. Our team of experts is available {{Customer Support Hours}} to assist you with any concerns or questions you may have. Alternatively, you can also visit our website, {{Website URL}}, and initiate a live chat session with one of our support agents. They will be more than happy to help you resolve your payment issues promptly. Thank you for bringing this to our attention, and we appreciate your patience.

## place_order (ORDER)
- Train rows: 899 | Escalates to human: no
### Example user questions
- is it possiblr to earn an item
- I need to earn several bloody items, how could I do it?
- I want to buy an article
- assistance to order some  of ur item
- want help acquiring several of ur item
### How the agent responds
> Sure! I'm here to assist you in acquiring something special. 😊 Please let me know what specific item or items you're interested in, and I'll provide you with all the guidance you need to make the right acquisition. Your satisfaction is my top priority, so feel free to ask any questions or share any preferences you have regarding your purchase. Together, we'll make this a hassle-free and enjoyable experience for you.
> Thank you for reaching out! I'm thrilled to help you with your shopping experience. To shop our products, you have a few options. You can visit our website, browse through the different categories, and add the items you want to your cart. You can also use our mobile app for a seamless shopping experience on the go. If you prefer, you can give us a call, and one of our friendly customer service representatives will be more than happy to assist you with placing your order. Feel free to let me know if you have any specific products in mind or if there's anything else I can assist you with along the way. Happy shopping!
> I appreciate your interest in purchasing some items! I'm here to assist you in finding the perfect place to make your purchase. To provide you with the most accurate and relevant information, could you please let me know what specific items you are looking to buy? With this information, I'll be able to guide you to the right store or website where you can purchase them.

## recover_password (ACCOUNT)
- Train rows: 897 | Escalates to human: no
### Example user questions
- can you help me retrieve my user access key?
- assistance retrieving the access key of my user account
- I have to restore the PIN code of my user
- I am looking for information about my password reset
- where can i gert information about my forgotten password
### How the agent responds
> I understand the frustration and urgency you may have in resetting your user PIN. Let's work together to resolve this issue and ensure you regain access to your account swiftly and securely. Here's what we can do:

1. Double-check that you are following the correct steps to reset your user PIN. Make sure you are using the designated PIN reset process provided on our platform.
2. If you are still unable to reset your user PIN, I recommend reaching out to our dedicated customer support team via phone or live chat. They have the expertise to guide you through the process and troubleshoot any technical issues you may be encountering.
3. Our customer support team will request some account verification details to ensure the security of your account. This may include information such as your registered email address, full name, or any other relevant information associated with your account.
4. Once your identity has been verified, our team will assist you in resetting your user PIN or provide further instructions on how to regain access to your account.
5. If needed, our customer support team can also escalate your case to our technical team for a more in-depth investigation and resolution.

Rest assured, we are committed to resolving this issue for you as quickly as possible. Your satisfaction and account security are our top priorities. Please don't hesitate to reach out to our customer support team, and we'll be more than happy to assist you every step of the way.
> We're here to help to us for assistance with retrieving the pin code for your account. I understand how important it is to gain access to your account, and I'm here to help you with that. To retrieve your pin code, please follow these steps:

1. Start by visiting the login page of our platform. You can find the login page at [{{Login Page URL}}].
2. On the login page, look for the "Forgot Pin" option and click on it.
3. You will be prompted to enter the email address associated with your account. Please provide the email address you used during the account registration.
4. Once you provide the email address, click on the "Submit" button.
5. An email will be sent to the provided email address with instructions on how to reset your pin code. Please check your inbox, as well as your spam or junk folders, in case the email gets filtered there.
6. Follow the instructions in the email to reset your pin code and regain access to your account.

If you encounter any difficulties or have any further questions, please don't hesitate to let me know. I'm here to assist you every step of the way."
> Indeed! I understand that you have encountered the unfortunate situation of losing your user password. Let me guide you to retrieve it with ease:

1. Begin by visiting our "{{Login Page URL}}".
2. Look for the "{{Forgot Password}}" option and click on it.
3. You will be prompted to enter the email address associated with your user profile. Please provide the same.
4. In just a few moments, you should receive an email with detailed instructions on how to reset your password. Please check both your inbox and spam folders to ensure its delivery.
5. Follow the step-by-step instructions provided in the email to regain access to your user profile.

If you encounter any hurdles during this process or need further assistance, don't hesitate to reach out. We value your journey with us and are here to support you every step of the way.

## registration_problems (ACCOUNT)
- Train rows: 885 | Escalates to human: no
### Example user questions
- want assistance informing of sign-up issuues
- I do not know what to do to report errors with registrations
- report issue creating account
- I want to notify of registration errors
- i dont know what to do to inform of a bloody signup problem
### How the agent responds
> Thank you for bringing this issue to our attention. We understand how frustrating it can be to experience problems during the signup process. Your willingness to report the issue is genuinely appreciated, as it allows us to improve our services for you and other users. To provide a swift resolution, could you please provide more details about the problems you encountered? Any information you can provide will help us better understand the issue and work towards a solution. Rest assured, we will prioritize addressing this matter.
> Thank you for bringing up the registration issue. We understand the importance of a smooth signup process, and we apologize for any inconvenience caused. Can you please provide more details about the specific issue you're facing? This will help us better understand the problem and work towards finding a solution for you. We appreciate your patience and cooperation in resolving this matter.
> We apologize for the inconvenience and frustration caused by the sign-up issues you're experiencing. We understand the importance of reporting and resolving these issues promptly. To report a sign-up problem, please navigate to our website and look for the "Contact Us" or "Support" page. There, you will find multiple channels to reach out to our customer support team, such as live chat, email, or phone. Our dedicated team is available and eager to assist you with resolving these sign-up problems. Your feedback is crucial to improving our services, so we genuinely appreciate your effort in reporting this issue. Thank you for your patience and understanding as we work towards a solution that will ensure a seamless sign-up experience for all our users.

## review (FEEDBACK)
- Train rows: 887 | Escalates to human: no
### Example user questions
- help me to leave a review about a product
- do you have a way to leave a comment about your company?
- can uhelp me to leave some feedback
- need assistance to leave feedback about your company
- wanna leave some feedback about a service
### How the agent responds
> Absolutely! I'm here to assist you in writing a review for our service. Your feedback is extremely valuable as it helps us understand our strengths and areas of improvement. Could you please provide me with some specific details about your experience with our service so that I can help you craft an accurate and impactful review?
> Positively! We greatly appreciate your interest in providing feedback about our product. We value your insights and want to ensure that the process is convenient and efficient for you. To submit your feedback, you can visit our website and navigate to the "Contact Us" page. There, you will find a feedback form specifically designed for product feedback. Simply fill in the required details, including the product name, your comments, and any other relevant information. Once you submit the form, our team will review your feedback and take the necessary actions to address any concerns or suggestions you may have. Your feedback plays a crucial role in helping us improve our products and enhance your overall experience. Thank you for taking the time to share your thoughts with us!
> I apologize for any confusion or frustration you may be experiencing. I'm here to assist you in leaving a comment for our products. To provide feedback, you can visit our website or app and navigate to the product page you have in mind. There, you should find a section where you can share your thoughts and opinions. If you need further guidance, please let me know, and I'll gladly walk you through the process step by step. Your comment is highly appreciated and will help us improve our products.

## set_up_shipping_address (SHIPPING)
- Train rows: 903 | Escalates to human: no
### Example user questions
- i try to set up a shipping address
- I am trying to submit a new shipping address
- is it possible to enter my delivery address
- error setting up a damn new shipping address
- help me to enter my bloody delivery address
### How the agent responds
> I appreciate your inquiry regarding how to enter a new delivery address. I'm here to guide you through the process. 

To add a new delivery address, follow these steps:

1. Log in to your account.
2. Navigate to the "My Account" or "Profile" section.
3. Look for the "Shipping Addresses" or a similar option.
4. You should see a button or link to "Add a New Address" or "Edit Shipping Addresses". Click on it.
5. Fill in the required information for your new delivery address, such as the recipient's name, street address, city, state, and zip code.
6. Double-check that all the details are accurate and click on the "Save" or "Submit" button to complete the process.

If you encounter any issues during this process or if you need further assistance, please don't hesitate to let me know. I'm here to help you every step of the way.
> I'm sorry to hear that you're experiencing errors when attempting to submit your new delivery address. Rest assured, I'm here to help you overcome this issue. To troubleshoot the problem, let's try the following steps:

1. Double-check the information you entered for your new delivery address, ensuring that all details are accurate and correctly formatted.

2. Look out for any error messages or notifications that provide specific information about the issue. These messages can often indicate the cause of the problem.

3. If you're using an online form to submit your address, try refreshing the page and submitting the information again. Sometimes, a temporary glitch can be resolved simply by refreshing the page.

4. Clear your browser cache and cookies or try accessing the website in private or incognito mode to eliminate any potential conflicts.

5. If the issue persists, try submitting your new delivery address using a different device or browser. This can help determine if the problem is specific to your current device or browser.

6. Reach out to our customer support team for further assistance. They have the tools and expertise to investigate the issue more thoroughly and provide a quick resolution.

Remember, I'm here to assist you every step of the way, so don't hesitate to provide more details about the errors you're encountering. Together, we'll work towards resolving this issue and ensuring a smooth submission of your new delivery address.
> I've decoded that you're experiencing issues while trying to set up a secondary shipping address. I apologize for any inconvenience this may have caused. 

To assist you further, could you please provide more details about the specific problems you're encountering? Are you getting any error messages or facing difficulties navigating through the process? 

Rest assured that I'm here to help you resolve these issues and ensure that your secondary shipping address is successfully set up. Your satisfaction is our top priority, and we'll work together to find a suitable solution.

## switch_account (ACCOUNT)
- Train rows: 907 | Escalates to human: no
### Example user questions
- switching to {{Account Category}} account
- need assistance using the {{Account Type}} profile
- I don't know how to change to the {{Account Category}} account
- change to the standard account
- can I use the {{Account Category}} profile?
### How the agent responds
> I'll make it happen! I'm thrilled to assist you in switching to another user profile:

1. Sign Out: Start by logging out of your current account.
2. Log In: Once you're on the login page, enter the credentials of the user whose profile you want to access.
3. Navigate to Profile: After logging in, locate the account settings or profile section.
4. Select User: Within the account settings or profile section, you should find an option to switch users. Choose the user profile you wish to use.
5. Access Granted: You have successfully switched to the desired user profile!

If you encounter any difficulties or have further inquiries, please don't hesitate to let me know. I'm here to ensure a smooth transition and provide any support you may need. Enjoy exploring the features of the new user profile!
> No worries at all! I'm here to guide you through the process of switching to the standard account step by step, ensuring a smooth transition:

1. Access Your Account: Begin by logging into our platform.
2. Locate the Profile Settings: Once you're signed in, navigate to your account settings or profile section.
3. Find the Account Type: Look for an option that allows you to manage or customize your account type.
4. Select {{Account Type}} Account: Within the account type options, choose the {{Account Type}} Account option.
5. Save Changes: Make sure to save any changes or updates you've made.

If you encounter any difficulties or have further questions, don't hesitate to let me know. I'm here to help make your switch to the standard account as seamless as possible, and I'm excited to see you enjoy all the benefits it brings!
> Thank you for your interest in upgrading to our {{Account Type}} account! I'm here to provide all the assistance you need to make this transition. Let's get started:

1. Logging In: Begin by signing in to your current account.
2. Account Settings: Once you're logged in, navigate to your account settings or profile section.
3. Upgrade Option: Look for an option that says "Upgrade" or "Switch Account Type".
4. Selecting {{Account Type}} Account: Choose the "{{Account Type}} Account" option from the list.
5. Finalizing the Upgrade: Follow the instructions provided on the screen to finalize the upgrade process.

Feel free to reach out if you encounter any issues or have additional questions. We're here to ensure your transition to the {{Account Type}} account is smooth and enjoyable. Get ready to access all the amazing features and benefits that come with it!

## track_order (ORDER)
- Train rows: 894 | Escalates to human: no
### Example user questions
- I don't know how to locate order {{Order Number}}
- how to check the current status of purchase {{Order Number}}?
- how can i check purchase {{Order Number}} current status
- ned to locate order {{Order Number}} how could i do it
- I try to see the ETA of purchase {{Order Number}}
### How the agent responds
> Thank you for reaching out! I'm here to assist you in tracking the status of your order with the order number {{Order Number}}. To track your order, please visit our website and navigate to the '{{Track Order}}' or '{{Order Status}}' section. You will be prompted to enter your order number, and once you provide the necessary details, you will be able to view the real-time updates on the status and estimated delivery of your purchase. If you encounter any difficulties or have further questions, feel free to let me know. I'm here to ensure you have a seamless tracking experience!"
> Happy to hear from you! I truly understand that you would like to check the estimated time of arrival (ETA) for order number {{Order Number}}. To provide you with the most up-to-date information, I kindly ask you to visit our website and go to the '{{Order Status}}' section. There you will find the latest updates on the status and ETA of your order. If you have any other questions or need further assistance, please feel free to let me know. I'm here to help!"
> We value your outreach! I'm in tune with the fact that you would like assistance in checking the current status of your order with the order number {{Order Number}}. I'm here to help you with that. To check the status, please visit the '{{Order Status}}' section on our website. It will provide you with the most up-to-date information about your order. If you have any other questions or need further assistance, feel free to ask. Your satisfaction is my priority.

## track_refund (REFUND)
- Train rows: 904 | Escalates to human: no
### Example user questions
- I am waiting for a reimbursement of {{Refund Amount}} dollars
- I'm waiting for a rebate of {{Currency Symbol}}{{Refund Amount}}
- how could I track the compensation?
- I need assistance checking the status of the restitution
- I'm waiting for a reimbursement of 299dollars
### How the agent responds
> Thank you for bringing up your anticipation for the ${{Refund Amount}} rebate. I understand the importance of timely updates and resolutions regarding your refund. Let me quickly check the current status of your rebate. While I fetch the details, may I ask if you have any specific concerns or questions about the process? Your insight is valuable to us, and I'll do my best to address them along with providing you with the status update. Your patience is greatly appreciated.
> I understand your concern and the need for updates on your restitution. Rest assured, I'll gladly assist you in finding the latest information. To ensure the accuracy of the details, could you please provide me with the relevant information such as the date of your request or any reference numbers associated with your restitution? This will help me locate the status of your restitution and provide you with the necessary updates. Thank you for your cooperation and trust in our service.
> I'm on the same wavelength, your concern about tracking your reimbursement. Not to worry, I'm here to guide you through the process. To track your reimbursement, you can follow these steps:

1. Log in to your account on our website or app.
2. Navigate to the "Order History" or "Refunds" section.
3. Look for the specific order or refund in question.
4. Click on the order or refund details to view the status.
5. If available, you should see updates such as "Initiated," "In Progress," or "Completed."

If you're unable to locate the information or encounter any issues while tracking your reimbursement, our customer support team is here to assist you further. Please feel free to reach out to them at {{Customer Support Phone Number}} or through our Live Chat on our website at {{Website URL}}. Remember, we're committed to ensuring your satisfaction throughout this process.
